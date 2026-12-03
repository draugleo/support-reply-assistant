"""Score retrieval runs A-D on the known-answer set.

  python eval/eval.py                  # tuning set, runs A-D
  python eval/eval.py --runs A,B,C     # skip the local bge reranker
  python eval/eval.py --split holdout --confirm-holdout   # Phase 7 only, once

Runs (all use src/retrieve.py, the same code /answer uses):
  A  vector search only, top 5
  B  hybrid: vector + keyword, fused with RRF, top 5
  C  hybrid top 30, reranked by Voyage rerank-3 to 5
  D  hybrid top 30, reranked locally by bge-reranker-v2-m3 to 5

Metrics (over answerable questions; trick questions have no gold chunks):
  Recall@5       a gold or also-relevant chunk is in the top 5
  Full recall@5  every gold group has a chunk in the top 5
  MRR            1 / rank of the first gold or also-relevant chunk (0 if not in top 5)
  Pool@30        every gold group is in the 30 candidates (the ceiling for C and D)

Voyage embeddings and rerank scores are cached in eval/cache/ (git-ignored), keyed
by model and input, so re-running costs no API calls. Per-question results go to
eval/runs/ (git-ignored) and a summary to eval/results/.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
import retrieve as R  # noqa: E402
import voyage  # noqa: E402
from check_questions import gold_groups, id_list, load  # noqa: E402
from index import connect  # noqa: E402

CACHE = ROOT / "eval" / "cache"
RUNS_DIR = ROOT / "eval" / "runs"
RESULTS_DIR = ROOT / "eval" / "results"
RUN_NAMES = {
    "A": "Vector only",
    "B": "Hybrid (vector + keyword, RRF)",
    "C": f"Hybrid + Voyage {voyage.RERANK_MODEL}",
    "D": "Hybrid + bge-reranker-v2-m3 (local)",
}


class Cache:
    """A JSON file of key -> value, saved after every new entry."""

    def __init__(self, name: str):
        self.path = CACHE / f"{name}.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    @staticmethod
    def key(*parts: str) -> str:
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    def get(self, key: str):
        return self.data.get(key)

    def put(self, key: str, value) -> None:
        self.data[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")


def embed_questions(questions: list[str]) -> list[list[float]]:
    cache = Cache("query-embeddings")
    keys = [Cache.key(voyage.EMBED_MODEL, str(voyage.EMBED_DIM), q) for q in questions]
    missing = [q for q, k in zip(questions, keys) if cache.get(k) is None]
    for start in range(0, len(missing), 64):
        batch = missing[start:start + 64]
        for q, v in zip(batch, voyage.embed(batch, input_type="query")):
            cache.put(Cache.key(voyage.EMBED_MODEL, str(voyage.EMBED_DIM), q), v)
    print(f"query embeddings: {len(questions) - len(missing)} cached, {len(missing)} new")
    return [cache.get(k) for k in keys]


def cached_scores(cache: Cache, model: str, question: str, hits: list[R.Hit], score_fn):
    key = Cache.key(model, question, *[f"{h.id}\x1e{h.text}" for h in hits])
    scores = cache.get(key)
    if scores is None:
        scores = score_fn(question, hits)
        cache.put(key, scores)
    return scores


def first_rank(ids: list[str], relevant: set[str]) -> int | None:
    return next((i for i, c in enumerate(ids, start=1) if c in relevant), None)


def score(ids: list[str], row: dict) -> dict:
    groups = gold_groups(row["gold_chunks"])
    relevant = {c for g in groups for c in g} | set(id_list(row["also_relevant"]))
    top5 = ids[:5]
    rank = first_rank(top5, relevant)
    return {
        "hit": rank is not None,
        "full": all(any(c in top5 for c in g) for g in groups),
        "rr": 1.0 / rank if rank else 0.0,
        "rank": rank,
        "missing_groups": ["|".join(g) for g in groups if not any(c in top5 for c in g)],
        "traps_in_top5": [c for c in top5 if c in set(id_list(row["trap_chunks"]))],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["tune", "holdout"], default="tune")
    parser.add_argument("--confirm-holdout", action="store_true",
                        help="required with --split holdout; score it once, in Phase 7")
    parser.add_argument("--runs", default="A,B,C,D")
    args = parser.parse_args()
    if args.split == "holdout" and not args.confirm_holdout:
        raise SystemExit("The held-out 20 are scored once, in Phase 7. "
                         "Add --confirm-holdout if that is what this run is.")
    runs = [r.strip().upper() for r in args.runs.split(",")]
    if not set(runs) <= set(RUN_NAMES):
        raise SystemExit(f"runs must be from {','.join(RUN_NAMES)}")
    load_dotenv(ROOT / ".env")

    rows = [r for r in load() if r["split"] == args.split and r["type"] != "trick"]
    print(f"{len(rows)} answerable {args.split} questions; runs {','.join(runs)}")
    vectors = embed_questions([r["question"] for r in rows])
    voyage_cache, bge_cache = Cache("voyage-rerank"), Cache("bge-rerank")

    records = []
    with connect() as conn:
        for n, (row, qvec) in enumerate(zip(rows, vectors), start=1):
            q = row["question"]
            vec = R.vector_search(conn, qvec)
            kw = R.keyword_search(conn, q)
            fused = R.rrf([vec, kw])
            ranked = {"A": [h.id for h in vec], "B": [h.id for h in fused]}
            if "C" in runs:
                s = cached_scores(voyage_cache, voyage.RERANK_MODEL, q, fused,
                                  lambda q, h: voyage.rerank(q, [x.text for x in h]))
                ranked["C"] = [h.id for h in R.apply_scores(fused, s, top=len(fused))]
            if "D" in runs:
                s = cached_scores(bge_cache, R.BGE_MODEL, q, fused, R.bge_scores)
                ranked["D"] = [h.id for h in R.apply_scores(fused, s, top=len(fused))]
            pool = [h.id for h in fused]
            groups = gold_groups(row["gold_chunks"])
            records.append({
                "id": row["id"], "type": row["type"], "question": q,
                "keyword_hits": len(kw),
                "pool_full": all(any(c in pool for c in g) for g in groups),
                "runs": {r: {"top5": ranked[r][:5], **score(ranked[r], row)} for r in runs},
            })
            print(f"  {n}/{len(rows)} {row['id']}", end="\r")
    print()

    n = len(records)
    summary = {}
    for r in runs:
        res = [rec["runs"][r] for rec in records]
        summary[r] = {
            "recall5": sum(x["hit"] for x in res) / n,
            "full5": sum(x["full"] for x in res) / n,
            "mrr": sum(x["rr"] for x in res) / n,
            "misses": [rec["id"] for rec in records if not rec["runs"][r]["hit"]],
            "partial": [rec["id"] for rec in records
                        if rec["runs"][r]["hit"] and not rec["runs"][r]["full"]],
        }
    pool = sum(rec["pool_full"] for rec in records) / n

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    lines = [f"# Retrieval eval, {args.split} set, {stamp}", "",
             f"{n} answerable questions. Embeddings {voyage.EMBED_MODEL}; "
             f"candidates {R.CANDIDATES} per search, RRF k={R.RRF_K}. "
             f"Pool@30 (every gold group in the 30 fused candidates): {pool:.0%}.", "",
             "| Run | Set-up | Recall@5 | Full recall@5 | MRR | Misses (no relevant chunk in top 5) "
             "| Partial (a gold group missing) |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in runs:
        s = summary[r]
        lines.append(f"| {r} | {RUN_NAMES[r]} | {s['recall5']:.0%} | {s['full5']:.0%} | "
                     f"{s['mrr']:.3f} | {' '.join(s['misses']) or '-'} | "
                     f"{' '.join(s['partial']) or '-'} |")
    report = "\n".join(lines) + "\n"
    print(report)

    RUNS_DIR.mkdir(exist_ok=True)
    RESULTS_DIR.mkdir(exist_ok=True)
    with (RUNS_DIR / f"{stamp}-{args.split}.jsonl").open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    (RESULTS_DIR / f"{stamp}-{args.split}.md").write_text(report, encoding="utf-8")
    print(f"per-question detail: eval/runs/{stamp}-{args.split}.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
