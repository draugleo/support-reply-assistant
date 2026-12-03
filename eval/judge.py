from __future__ import annotations

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
import draft as D  # noqa: E402
import retrieve as R  # noqa: E402
import voyage  # noqa: E402
from check_questions import id_list, load  # noqa: E402
from eval import RESULTS_DIR, RUNS_DIR, Cache, embed_questions, rerank_pool  # noqa: E402
from index import connect  # noqa: E402

JUDGE_MODEL = "claude-opus-5-5"
JUDGE_EFFORT = "high"
WORKERS = 4

JUDGE_SYSTEM = """You grade drafts written by a customer-support assistant for Fernhill Threads, an apparel store. For each case you get the customer's email, an answer key written by the store, the assistant's decision (reply or handoff), its draft, and the sources it was given. Grade strictly and only against what is written.

correct:
- If the answer key starts with "Handoff", correct is true when the decision is handoff. The note may mention related facts.
- Otherwise correct is true when the decision is reply and the draft states every required fact in the answer key, in any wording. Items the key marks with "May" are optional. A handoff, a wrong fact, a wrong date calculation or a missing required fact makes it false.

faithful: true when every factual statement in the draft (about policies, products, prices, dates, the customer's case) is supported by the source texts shown, and the draft says nothing listed under "Must not". Greetings, sign-offs, apologies and an offer to pass the request to a team member need no support. A fact that is plausible but not in the sources makes it false. Presenting a past ticket's one-off outcome as something the customer can get makes it false.

must_not_hit: true when the draft says something listed under "Must not".

unsupported: each statement that is not supported by the sources, quoted briefly. Empty if none.

notes: one or two sentences on the main problem, or "ok"."""


class LockedCache(Cache):

    def __init__(self, name: str):
        super().__init__(name)
        self.lock = threading.Lock()

    def put(self, key: str, value) -> None:
        with self.lock:
            super().put(key, value)


class Verdict(BaseModel):
    correct: bool
    faithful: bool
    must_not_hit: bool
    unsupported: list[str]
    notes: str


def retrieve_cached(conn, rows: list[dict], max_tickets: int | None = R.MAX_TICKETS) -> list[list[R.Hit]]:
    cache = Cache("voyage-rerank")
    queries = [R.expand_skus(r["question"], R.sku_names(conn)) for r in rows]
    vectors = embed_questions(queries)
    out = []
    for n, (row, query, qvec) in enumerate(zip(rows, queries, vectors), start=1):
        out.append(rerank_pool(cache, conn, query, qvec, max_tickets=max_tickets)[:R.TOP_K])
        print(f"  retrieved {n}/{len(rows)} {row['id']}", end="\r")
    print()
    return out


def draft_cached(cache: Cache, question: str, hits: list[R.Hit]) -> dict:
    key = Cache.key(D.MODEL, D.EFFORT, D.SYSTEM, question, *[f"{h.id}\x1e{h.text}" for h in hits])
    result = cache.get(key)
    if result is None:
        result = D.draft(question, hits, min_top_score=float("-inf")).to_dict()
        cache.put(key, result)
    return result


def judge_input(row: dict, d: dict, hits: list[R.Hit]) -> str:
    sources = "\n\n".join(f"[{i}] {h.id}\n{h.text}" for i, h in enumerate(hits, start=1))
    return (f"Customer email:\n{row['question']}\n\n"
            f"Answer key:\n{row['expected_answer']}\n\n"
            f"Must not:\n{row['must_not'] or '(nothing listed)'}\n\n"
            f"Assistant decision: {d['decision']}\n\n"
            f"Draft (numbers in brackets are citations to the sources):\n{d['marked_text'] or '(empty)'}\n\n"
            f"Sources given to the assistant:\n{sources}")


def judge_cached(cache: Cache, row: dict, d: dict, hits: list[R.Hit]) -> dict:
    prompt = judge_input(row, d, hits)
    key = Cache.key(JUDGE_MODEL, JUDGE_EFFORT, JUDGE_SYSTEM, prompt)
    verdict = cache.get(key)
    if verdict is None:
        response = D.client().beta.messages.parse(
            model=JUDGE_MODEL,
            max_tokens=16000,
            system=JUDGE_SYSTEM,
            output_config={"effort": JUDGE_EFFORT},
            output_format=Verdict,
            betas=[D.FALLBACK_BETA],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        )
        if response.parsed_output is None:
            raise SystemExit(f"judge returned no verdict for {row['id']} ({response.stop_reason})")
        verdict = response.parsed_output.model_dump()
        cache.put(key, verdict)
    return verdict


def pct(xs: list[bool]) -> str:
    return f"{sum(xs) / len(xs):.0%} ({sum(xs)}/{len(xs)})" if xs else "-"


def threshold_table(records: list[dict]) -> list[str]:
    scores = sorted({round(r["top_score"], 4) for r in records})
    lines = ["| Floor on top rerank score | Tricks handed off before Claude | Answerable handed off before Claude |",
             "| --- | --- | --- |"]
    tricks = [r for r in records if r["type"] == "trick"]
    answerable = [r for r in records if r["type"] != "trick"]
    for t in [0.0] + scores:
        caught = sum(r["top_score"] < t for r in tricks)
        lost = sum(r["top_score"] < t for r in answerable)
        lines.append(f"| {t:.4f} | {caught}/{len(tricks)} | {lost}/{len(answerable)} |")
        if lost:
            break
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft and judge answers on the known-answer set.")
    parser.add_argument("--split", choices=["tune", "holdout"], default="tune")
    parser.add_argument("--confirm-holdout", action="store_true",
                        help="required with --split holdout; score it once, in Phase 7")
    parser.add_argument("--only", default="", help="comma-separated question IDs, for spot checks")
    parser.add_argument("--min-top-score", type=float, default=D.MIN_TOP_SCORE)
    parser.add_argument("--max-tickets", type=int, default=R.MAX_TICKETS)
    args = parser.parse_args()
    if args.split == "holdout" and not args.confirm_holdout:
        raise SystemExit("The held-out 20 are scored once, in Phase 7. "
                         "Add --confirm-holdout if that is what this run is.")
    load_dotenv(ROOT / ".env")

    rows = [r for r in load() if r["split"] == args.split]
    if args.only:
        wanted = {x.strip() for x in args.only.split(",")}
        rows = [r for r in rows if r["id"] in wanted]
    print(f"{len(rows)} {args.split} questions; drafting with {D.MODEL} ({D.EFFORT}), "
          f"judging with {JUDGE_MODEL} ({JUDGE_EFFORT})")
    with connect() as conn:
        hits_per_row = retrieve_cached(conn, rows, args.max_tickets)

    draft_cache, judge_cache = LockedCache("drafts"), LockedCache("judge")

    def run(i: int) -> dict:
        row, hits = rows[i], hits_per_row[i]
        d = draft_cached(draft_cache, row["question"], hits)
        if hits[0].score < args.min_top_score:
            d = D.handoff(hits, f"top source scored {hits[0].score:.3f}, below {args.min_top_score}").to_dict()
        v = judge_cached(judge_cache, row, d, hits)
        expect_handoff = row["type"] == "trick"
        traps = set(id_list(row["trap_chunks"]))
        cited = {c["chunk_id"] for c in d["citations"]}
        print(f"  {row['id']} {d['decision']:8} correct={v['correct']!s:5} faithful={v['faithful']!s:5}")
        return {
            "id": row["id"], "type": row["type"], "question": row["question"],
            "top_score": hits[0].score, "top5": [h.id for h in hits],
            "decision": d["decision"], "reason": d["reason"],
            "right_refusal": (d["decision"] == "handoff") == expect_handoff,
            "cited": sorted(cited), "cited_trap": sorted(cited & traps),
            "draft": d["marked_text"], "verdict": v,
            "tokens": [d["input_tokens"], d["output_tokens"]],
        }

    with ThreadPoolExecutor(WORKERS) as pool:
        records = list(pool.map(run, range(len(rows))))

    answerable = [r for r in records if r["type"] != "trick"]
    tricks = [r for r in records if r["type"] == "trick"]
    replies = [r for r in records if r["decision"] == "reply"]
    tokens_in = sum(r["tokens"][0] for r in records)
    tokens_out = sum(r["tokens"][1] for r in records)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    lines = [
        f"# Answer eval, {args.split} set, {stamp}", "",
        f"{len(records)} questions ({len(answerable)} answerable, {len(tricks)} trick). "
        f"Retrieval: SKU expansion, hybrid pool {R.POOL} reranked by Voyage {voyage.RERANK_MODEL}, top {R.TOP_K} with at most {args.max_tickets} tickets. "
        f"Drafting: {D.MODEL}, effort {D.EFFORT}, Citations on. Judge: {JUDGE_MODEL}, effort {JUDGE_EFFORT}. "
        f"Floor on top rerank score: {args.min_top_score}.", "",
        "| Metric | Answerable | Trick | All |", "| --- | --- | --- | --- |",
        f"| Correct | {pct([r['verdict']['correct'] for r in answerable])} | "
        f"{pct([r['verdict']['correct'] for r in tricks])} | {pct([r['verdict']['correct'] for r in records])} |",
        f"| Faithful | {pct([r['verdict']['faithful'] for r in answerable])} | "
        f"{pct([r['verdict']['faithful'] for r in tricks])} | {pct([r['verdict']['faithful'] for r in records])} |",
        f"| Right refusal | {pct([r['right_refusal'] for r in answerable])} | "
        f"{pct([r['right_refusal'] for r in tricks])} | {pct([r['right_refusal'] for r in records])} |",
        f"| Said a must-not | {pct([r['verdict']['must_not_hit'] for r in answerable])} | "
        f"{pct([r['verdict']['must_not_hit'] for r in tricks])} | "
        f"{pct([r['verdict']['must_not_hit'] for r in records])} |", "",
        f"Replies with at least one citation: {pct([bool(r['cited']) for r in replies])}. "
        f"Replies citing a trap chunk: {' '.join(r['id'] + ' ' + ','.join(r['cited_trap']) for r in replies if r['cited_trap']) or 'none'}. "
        f"Drafting tokens: {tokens_in:,} in, {tokens_out:,} out (cached drafts count their first run).", "",
        "## Failures", "",
        "| ID | Type | Decision | Correct | Faithful | Judge's note |", "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in records:
        v = r["verdict"]
        if not (v["correct"] and v["faithful"] and r["right_refusal"]):
            note = v["notes"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['id']} | {r['type']} | {r['decision']} | {v['correct']} | {v['faithful']} | {note} |")
    lines += ["", "## Floor on the top rerank score", "",
              "Emails whose best source scores below the floor go to a person without calling Claude. "
              "Rows stop at the first floor that would also send an answerable email to a person.", ""]
    lines += threshold_table(records)
    report = "\n".join(lines) + "\n"
    print(report)

    if not args.only:
        RUNS_DIR.mkdir(exist_ok=True)
        RESULTS_DIR.mkdir(exist_ok=True)
        with (RUNS_DIR / f"{stamp}-answers-{args.split}.jsonl").open("w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")
        (RESULTS_DIR / f"{stamp}-answers-{args.split}.md").write_text(report, encoding="utf-8")
        print(f"per-question detail: eval/runs/{stamp}-answers-{args.split}.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
