from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from index import connect  # noqa: E402

SUMMARY = """
select count(*),
       count(*) filter (where decision = 'reply'),
       count(*) filter (where decision = 'handoff'),
       count(*) filter (where review_action = 'approved'),
       count(*) filter (where review_action = 'edited'),
       count(*) filter (where review_action = 'rejected'),
       count(*) filter (where review_action = 'handed_off'),
       count(*) filter (where review_action = 'timed_out'),
       count(*) filter (where review_action is null),
       count(*) filter (where sent_at is not null),
       round(avg(edit_similarity) filter (where review_action = 'edited')::numeric, 3),
       round(percentile_cont(0.5) within group (order by latency_ms)::numeric / 1000, 1),
       round(max(latency_ms)::numeric / 1000, 1),
       round(percentile_cont(0.5) within group (order by extract(epoch from reviewed_at - created_at))
             filter (where review_action in ('approved', 'edited', 'rejected'))::numeric / 60, 1)
from runs where created_at >= %s and coalesce(gmail_message_id, '') not like 'test-%%'
"""

RECENT = """
select created_at, decision, coalesce(review_action, '-'), sent_at is not null, latency_ms, subject
from runs where created_at >= %s and coalesce(gmail_message_id, '') not like 'test-%%'
order by created_at desc limit %s
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarise the run log written by the /answer service.")
    parser.add_argument("--since", default="1970-01-01", help="only runs on or after this date (YYYY-MM-DD)")
    parser.add_argument("--recent", type=int, default=20, help="how many recent runs to list")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    with connect() as conn:
        s = conn.execute(SUMMARY, (args.since,)).fetchone()
        recent = conn.execute(RECENT, (args.since, args.recent)).fetchall()
    labels = ["runs", "drafted replies", "handoffs", "approved unchanged", "edited then sent", "rejected",
              "handed off", "timed out", "awaiting review", "sent", "mean similarity of edited replies",
              "median drafting time (s)", "slowest drafting time (s)", "median time to review (min)"]
    for label, value in zip(labels, s):
        print(f"{label:36} {value if value is not None else '-'}")
    if recent:
        print()
        for created, decision, action, was_sent, ms, subject in recent:
            print(f"{created:%Y-%m-%d %H:%M}  {decision:8} {action:11} {'sent' if was_sent else '    '}  "
                  f"{ms / 1000:5.1f}s  {subject[:60]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
