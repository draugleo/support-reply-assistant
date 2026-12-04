from __future__ import annotations

import difflib
import re
from pathlib import Path

from psycopg.types.json import Jsonb

SCHEMA = Path(__file__).resolve().parent / "runs.sql"
REVIEW_LIMIT = 2800
EMAIL_EXCERPT = 900

ACTIONS = {"send", "reject", "handoff", "timeout"}


class ReviewError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def ensure_schema(conn) -> None:
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    conn.commit()


def find_by_message(conn, message_id: str) -> tuple[str, dict] | None:
    row = conn.execute("select id, result from runs where gmail_message_id = %s",
                       (message_id,)).fetchone()
    return (str(row[0]), row[1]) if row else None


def insert(conn, *, message_id: str | None, thread_id: str | None, sender: str | None,
           subject: str, body: str, result: dict, latency_ms: int) -> str:
    sources = result.get("sources") or []
    top = sources[0]["score"] if sources else None
    row = conn.execute(
        """insert into runs (gmail_message_id, gmail_thread_id, sender, subject, body,
                             decision, draft, reason, top_score, latency_ms, result)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           on conflict (gmail_message_id) do nothing
           returning id""",
        (message_id or None, thread_id or None, sender or None, subject, body,
         result["decision"], result["text"], result.get("reason", ""), top, latency_ms,
         Jsonb(result)),
    ).fetchone()
    conn.commit()
    if row is None:
        existing = find_by_message(conn, message_id)
        return existing[0]
    return str(row[0])


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, normalise(a), normalise(b)).ratio(), 4)


def review(conn, run_id: str, action: str, final_text: str = "", reviewer: str = "",
           note: str = "") -> dict:
    if action not in ACTIONS:
        raise ReviewError(422, f"action must be one of {sorted(ACTIONS)}")
    row = conn.execute("select decision, draft, review_action from runs where id = %s",
                       (run_id,)).fetchone()
    if row is None:
        raise ReviewError(404, "run not found")
    decision, draft, done = row
    if done:
        raise ReviewError(409, f"run already reviewed: {done}")

    final, sim = None, None
    if action == "send":
        if decision != "reply":
            raise ReviewError(409, "a handoff run has no draft to send")
        final = (final_text or "").strip()
        if not final:
            raise ReviewError(422, "send needs a non-empty final_text")
        sim = similarity(draft, final)
        stored = "approved" if normalise(final) == normalise(draft) else "edited"
    else:
        stored = {"reject": "rejected", "handoff": "handed_off", "timeout": "timed_out"}[action]

    conn.execute(
        """update runs set review_action = %s, final_text = %s, edit_similarity = %s,
                           reviewer = %s, review_note = %s, reviewed_at = now()
           where id = %s""",
        (stored, final, sim, reviewer or None, note or None, run_id),
    )
    conn.commit()
    return {"run_id": run_id, "review_action": stored, "send": final is not None,
            "final_text": final or "", "edit_similarity": sim}


def mark_sent(conn, run_id: str, sent_message_id: str) -> dict:
    row = conn.execute(
        """update runs set sent_message_id = %s, sent_at = now()
           where id = %s and final_text is not null and sent_at is null
           returning id""",
        (sent_message_id, run_id),
    ).fetchone()
    conn.commit()
    if row is None:
        exists = conn.execute("select sent_at, final_text from runs where id = %s",
                              (run_id,)).fetchone()
        if exists is None:
            raise ReviewError(404, "run not found")
        if exists[1] is None:
            raise ReviewError(409, "run has no approved text to send")
        raise ReviewError(409, "run already marked sent")
    return {"run_id": run_id, "sent": True}


def clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def review_text(sender: str, subject: str, body: str, result: dict) -> str:
    head = "Draft reply, needs your review" if result["decision"] == "reply" \
        else "Handoff: the sources do not answer this, a person should reply"
    lines = [f"*{head}*", f"From: {sender or 'unknown'}", f"Subject: {subject or '(none)'}",
             "", "*Customer email*", clip(body, EMAIL_EXCERPT), ""]
    srcs = "\n".join(f"[{s['n']}] {s['chunk_id']} (rerank {s['score']:.2f})"
                     for s in result.get("sources") or [])
    label = "*Draft (numbers mark the cited source)*" if result["decision"] == "reply" \
        else "*Note for the agent*"
    before = "\n".join(lines) + f"\n{label}\n"
    after = f"\n\n*Sources*\n{srcs}"
    if result.get("reason") and result["decision"] == "handoff":
        after += f"\nReason: {result['reason']}"
    room = max(200, REVIEW_LIMIT - len(before) - len(after))
    return before + clip(result.get("marked_text") or result.get("text") or "", room) + after
