"""Embed the corpus chunks with Voyage and load them into Postgres (pgvector).

  python src/index.py --dry-run   # chunk and count; needs no keys or database
  python src/index.py             # create the schema, embed new or changed chunks, upsert, prune
  python src/index.py --check     # report what is in the database

Re-runnable: each row stores a hash of (model, dimension, text). A chunk whose
hash is unchanged is not sent to Voyage again; rows whose chunk no longer
exists in the corpus are deleted. Reads VOYAGE_API_KEY and DATABASE_URL from
.env (see .env.example).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from chunker import Chunk, build_chunks  # noqa: E402

SCHEMA = ROOT / "src" / "schema.sql"
EMBED_MODEL = "voyage-4"
EMBED_DIM = 1024  # must match vector(1024) in schema.sql
VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
BATCH_SIZE = 16  # ~2-3K tokens per call; one call must fit the free tier's tokens/minute
MAX_RETRIES = 8
RATE_LIMIT_WAIT = 65  # the free tier limits tokens per minute, so wait out the minute


def embed_hash(text: str) -> str:
    return hashlib.sha256(f"{EMBED_MODEL}|{EMBED_DIM}|{text}".encode()).hexdigest()


def embed(texts: list[str], api_key: str, input_type: str = "document") -> list[list[float]]:
    """Embed one batch, retrying on rate limits and server errors."""
    body = {"input": texts, "model": EMBED_MODEL, "input_type": input_type,
            "output_dimension": EMBED_DIM}
    headers = {"Authorization": f"Bearer {api_key}"}
    for attempt in range(MAX_RETRIES):
        r = requests.post(VOYAGE_URL, json=body, headers=headers, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            default = RATE_LIMIT_WAIT if r.status_code == 429 else min(60, 5 * 2 ** attempt)
            wait = float(r.headers.get("Retry-After") or default)
            print(f"  Voyage {r.status_code} ({r.text[:120].strip()}); waiting {wait:.0f}s")
            time.sleep(wait)
            continue
        if r.status_code != 200:
            raise SystemExit(f"Voyage error {r.status_code}: {r.text[:300]}")
        data = sorted(r.json()["data"], key=lambda d: d["index"])
        vectors = [d["embedding"] for d in data]
        if len(vectors) != len(texts) or any(len(v) != EMBED_DIM for v in vectors):
            raise SystemExit("Voyage returned the wrong number or size of vectors")
        return vectors
    raise SystemExit("Voyage still rate-limited after retries")


def to_pgvector(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def connect():
    import psycopg

    url = os.environ.get("DATABASE_URL", "")
    if not url or "user:password@host" in url:
        raise SystemExit("Set DATABASE_URL in .env (Supabase: Project Settings > Database)")
    # prepare_threshold=None: Supabase's transaction pooler (port 6543) does not
    # support prepared statements.
    return psycopg.connect(url, prepare_threshold=None, connect_timeout=30)


def run_index(chunks: list[Chunk]) -> None:
    api_key = os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        raise SystemExit("Set VOYAGE_API_KEY in .env")
    with connect() as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        existing = dict(conn.execute("select id, embed_hash from chunks").fetchall())

        todo = [c for c in chunks if existing.get(c.id) != embed_hash(c.text)]
        todo_ids = {c.id for c in todo}
        print(f"{len(chunks)} chunks; {len(chunks) - len(todo)} unchanged, "
              f"{len(todo)} to embed with {EMBED_MODEL}")

        upsert = """
            insert into chunks (id, doc_type, source, title, heading, text, words,
                                embed_model, embed_hash, embedding, indexed_at)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector, now())
            on conflict (id) do update set
                doc_type = excluded.doc_type, source = excluded.source,
                title = excluded.title, heading = excluded.heading,
                text = excluded.text, words = excluded.words,
                embed_model = excluded.embed_model, embed_hash = excluded.embed_hash,
                embedding = excluded.embedding, indexed_at = now()
        """
        for start in range(0, len(todo), BATCH_SIZE):
            batch = todo[start:start + BATCH_SIZE]
            vectors = embed([c.text for c in batch], api_key)
            with conn.cursor() as cur:
                cur.executemany(upsert, [
                    (c.id, c.doc_type, c.source, c.title, c.heading, c.text, c.words,
                     EMBED_MODEL, embed_hash(c.text), to_pgvector(v))
                    for c, v in zip(batch, vectors)
                ])
            conn.commit()  # keep finished batches if a later one fails
            print(f"  embedded {start + len(batch)}/{len(todo)}")

        # Metadata-only changes (same text, new heading or source) skip embedding.
        with conn.cursor() as cur:
            cur.executemany(
                "update chunks set doc_type=%s, source=%s, title=%s, heading=%s, words=%s"
                " where id=%s",
                [(c.doc_type, c.source, c.title, c.heading, c.words, c.id)
                 for c in chunks if c.id not in todo_ids],
            )
        gone = sorted(set(existing) - {c.id for c in chunks})
        if gone:
            conn.execute("delete from chunks where id = any(%s)", (gone,))
            print(f"deleted {len(gone)} rows no longer in the corpus")
        conn.commit()
    run_check(chunks)


def run_check(chunks: list[Chunk]) -> int:
    with connect() as conn:
        rows = conn.execute(
            "select doc_type, count(*) from chunks group by doc_type order by doc_type"
        ).fetchall()
        hashes = dict(conn.execute("select id, embed_hash from chunks").fetchall())
        models = [m for (m,) in conn.execute("select distinct embed_model from chunks")]
        empty_tsv = conn.execute(
            "select count(*) from chunks where tsv = ''::tsvector").fetchone()[0]
    stale = [c.id for c in chunks if hashes.get(c.id) != embed_hash(c.text)]
    extra = sorted(set(hashes) - {c.id for c in chunks})
    print("database:", ", ".join(f"{t} {n}" for t, n in rows) or "empty",
          f"| total {len(hashes)} | model {', '.join(models) or '-'}")
    problems = []
    if stale:
        problems.append(f"{len(stale)} chunks missing or out of date (e.g. {stale[0]})")
    if extra:
        problems.append(f"{len(extra)} rows not in the corpus (e.g. {extra[0]})")
    if empty_tsv:
        problems.append(f"{empty_tsv} rows with an empty full-text vector")
    for p in problems:
        print("PROBLEM", p)
    if not problems:
        print("in sync with the corpus")
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="count only; no API or DB")
    mode.add_argument("--check", action="store_true", help="compare the DB with the corpus")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    chunks = build_chunks()

    if args.dry_run:
        words = sum(len(c.text.split()) for c in chunks)
        batches = -(-len(chunks) // BATCH_SIZE)
        print(f"{len(chunks)} chunks, {words} words (~{int(words * 1.35)} tokens), "
              f"{batches} Voyage calls of up to {BATCH_SIZE} with {EMBED_MODEL} "
              f"at {EMBED_DIM} dims")
        return 0
    if args.check:
        return run_check(chunks)
    run_index(chunks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
