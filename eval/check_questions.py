"""Validate eval/questions.csv against the chunker, and assign the split.

  python eval/check_questions.py                 # validate only
  python eval/check_questions.py --assign-split  # fill empty split cells, then validate

The split is stratified by question type and drawn with a fixed seed, so the
held-out questions are not hand-picked. Run --assign-split once; after that the
split column is fixed and must not be changed.
"""

from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from chunker import build_chunks  # noqa: E402

QUESTIONS = ROOT / "eval" / "questions.csv"
COLUMNS = ["id", "type", "split", "question", "gold_chunks", "also_relevant",
           "trap_chunks", "expected_answer", "must_not", "trap"]
TYPE_COUNTS = {"direct": 40, "paraphrase": 10, "trick": 10}
HOLDOUT_COUNTS = {"direct": 13, "paraphrase": 3, "trick": 4}  # 20 of 60
SEED = 20261203


def gold_groups(cell: str) -> list[list[str]]:
    """'a|b;c' -> [['a', 'b'], ['c']]: every group is needed, any id in a group counts."""
    return [g.split("|") for g in cell.split(";")] if cell else []


def id_list(cell: str) -> list[str]:
    return cell.split(";") if cell else []


def load() -> list[dict]:
    with QUESTIONS.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise SystemExit(f"columns are {reader.fieldnames}, expected {COLUMNS}")
        return list(reader)


def save(rows: list[dict]) -> None:
    with QUESTIONS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def assign_split(rows: list[dict]) -> None:
    if any(r["split"] for r in rows):
        raise SystemExit("split already assigned; it must not be redrawn")
    rng = random.Random(SEED)
    for qtype, n_holdout in HOLDOUT_COUNTS.items():
        ids = sorted(r["id"] for r in rows if r["type"] == qtype)
        holdout = set(rng.sample(ids, n_holdout))
        for r in rows:
            if r["type"] == qtype:
                r["split"] = "holdout" if r["id"] in holdout else "tune"
    save(rows)


def validate(rows: list[dict]) -> list[str]:
    known = {c.id for c in build_chunks()}
    errors = []
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        errors.append("duplicate question ids")
    types = Counter(r["type"] for r in rows)
    if dict(types) != TYPE_COUNTS:
        errors.append(f"type counts {dict(types)}, expected {TYPE_COUNTS}")
    for r in rows:
        q = r["id"]
        if not r["question"] or not r["expected_answer"]:
            errors.append(f"{q}: question and expected_answer are required")
        groups = gold_groups(r["gold_chunks"])
        if r["type"] == "trick" and groups:
            errors.append(f"{q}: trick questions have no gold chunks")
        if r["type"] != "trick" and not groups:
            errors.append(f"{q}: needs at least one gold chunk")
        referenced = [c for g in groups for c in g]
        referenced += id_list(r["also_relevant"]) + id_list(r["trap_chunks"])
        for chunk_id in referenced:
            if chunk_id not in known:
                errors.append(f"{q}: unknown chunk id {chunk_id}")
        gold_ids = {c for g in groups for c in g}
        overlap = gold_ids & set(id_list(r["trap_chunks"]))
        if overlap:
            errors.append(f"{q}: {sorted(overlap)} is both gold and a trap")
        if r["split"] not in ("tune", "holdout", ""):
            errors.append(f"{q}: split must be tune or holdout")
    splits = Counter((r["type"], r["split"]) for r in rows if r["split"])
    if splits:
        for qtype, n in HOLDOUT_COUNTS.items():
            if splits[(qtype, "holdout")] != n:
                errors.append(f"{qtype}: {splits[(qtype, 'holdout')]} held out, expected {n}")
    return errors


def main() -> int:
    rows = load()
    if "--assign-split" in sys.argv:
        assign_split(rows)
        rows = load()
    errors = validate(rows)
    for e in errors:
        print("ERROR", e)
    if errors:
        return 1
    multi = sum(len(gold_groups(r["gold_chunks"])) > 1 for r in rows)
    traps = sum(bool(r["trap_chunks"]) for r in rows if r["type"] != "trick")
    print(f"{len(rows)} questions OK: {dict(Counter(r['type'] for r in rows))}")
    print(f"split: {dict(Counter(r['split'] or 'unassigned' for r in rows))}")
    print(f"multi-part (2+ gold groups): {multi}; answerable with a trap chunk: {traps}")
    for qtype in TYPE_COUNTS:
        held = [r["id"] for r in rows if r["type"] == qtype and r["split"] == "holdout"]
        print(f"held out ({qtype}): {' '.join(held)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
