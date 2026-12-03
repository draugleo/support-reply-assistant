"""Voyage AI calls shared by indexing and retrieval: embeddings and reranking.

Without a payment method on file, Voyage allows 3 requests a minute and a small
token budget per minute, so every call retries on 429 after waiting out the
minute, and on server errors with backoff.
"""

from __future__ import annotations

import os
import time

import requests

EMBED_MODEL = "voyage-4"
EMBED_DIM = 1024  # must match vector(1024) in schema.sql
RERANK_MODEL = "rerank-3"
EMBED_URL = "https://api.voyageai.com/v1/embeddings"
RERANK_URL = "https://api.voyageai.com/v1/rerank"
MAX_RETRIES = 8
RATE_LIMIT_WAIT = 65  # the free tier limits requests and tokens per minute


def api_key() -> str:
    key = os.environ.get("VOYAGE_API_KEY")
    if not key:
        raise SystemExit("Set VOYAGE_API_KEY in .env")
    return key


def post(url: str, body: dict) -> dict:
    """POST to Voyage, retrying on rate limits and server errors."""
    headers = {"Authorization": f"Bearer {api_key()}"}
    for attempt in range(MAX_RETRIES):
        r = requests.post(url, json=body, headers=headers, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            default = RATE_LIMIT_WAIT if r.status_code == 429 else min(60, 5 * 2 ** attempt)
            wait = float(r.headers.get("Retry-After") or default)
            print(f"  Voyage {r.status_code} ({r.text[:120].strip()}); waiting {wait:.0f}s")
            time.sleep(wait)
            continue
        if r.status_code != 200:
            raise SystemExit(f"Voyage error {r.status_code}: {r.text[:300]}")
        return r.json()
    raise SystemExit("Voyage still rate-limited after retries")


def embed(texts: list[str], input_type: str = "document") -> list[list[float]]:
    """Embed one batch. input_type is 'document' for chunks, 'query' for questions."""
    data = post(EMBED_URL, {"input": texts, "model": EMBED_MODEL, "input_type": input_type,
                            "output_dimension": EMBED_DIM})["data"]
    vectors = [d["embedding"] for d in sorted(data, key=lambda d: d["index"])]
    if len(vectors) != len(texts) or any(len(v) != EMBED_DIM for v in vectors):
        raise SystemExit("Voyage returned the wrong number or size of vectors")
    return vectors


def rerank(query: str, documents: list[str]) -> list[float]:
    """Relevance score for each document, in the order given."""
    data = post(RERANK_URL, {"query": query, "documents": documents,
                             "model": RERANK_MODEL})["data"]
    scores = [0.0] * len(documents)
    for d in data:
        scores[d["index"]] = d["relevance_score"]
    return scores
