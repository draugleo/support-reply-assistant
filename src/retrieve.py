from __future__ import annotations

import re
from dataclasses import dataclass

import voyage

CANDIDATES = 30
POOL = 50
TOP_K = 5
MAX_TICKETS = 2
RRF_K = 60
BGE_MODEL = "BAAI/bge-reranker-v2-m3"


@dataclass
class Hit:
    id: str
    text: str
    score: float


def to_pgvector(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def vector_search(conn, query_vector: list[float], k: int = CANDIDATES) -> list[Hit]:
    rows = conn.execute(
        "select id, text, 1 - (embedding <=> %s::vector) as similarity"
        " from chunks order by embedding <=> %s::vector limit %s",
        (to_pgvector(query_vector), to_pgvector(query_vector), k),
    ).fetchall()
    return [Hit(i, t, float(s)) for i, t, s in rows]


KEYWORD_SQL = """
with q as (
    select (select string_agg(quote_literal(lexeme), ' | ')
            from unnest(tsvector_to_array(to_tsvector('english', %s))) as lexeme
           )::tsquery as tq
)
select id, text, ts_rank(tsv, q.tq, 1) as rank
from chunks, q
where tsv @@ q.tq
order by rank desc, id
limit %s
"""


def keyword_search(conn, question: str, k: int = CANDIDATES) -> list[Hit]:
    rows = conn.execute(KEYWORD_SQL, (question, k)).fetchall()
    return [Hit(i, t, float(s)) for i, t, s in rows]


def rrf(lists: list[list[Hit]], k: int = RRF_K, top: int = CANDIDATES) -> list[Hit]:
    scores: dict[str, float] = {}
    texts: dict[str, str] = {}
    for hits in lists:
        for rank, h in enumerate(hits, start=1):
            scores[h.id] = scores.get(h.id, 0.0) + 1.0 / (k + rank)
            texts[h.id] = h.text
    order = sorted(scores, key=lambda i: (-scores[i], i))[:top]
    return [Hit(i, texts[i], scores[i]) for i in order]


def apply_scores(hits: list[Hit], scores: list[float], top: int = TOP_K) -> list[Hit]:
    ranked = sorted(zip(hits, scores), key=lambda p: (-p[1], p[0].id))[:top]
    return [Hit(h.id, h.text, float(s)) for h, s in ranked]


def rerank_voyage(question: str, hits: list[Hit], top: int = TOP_K) -> list[Hit]:
    return apply_scores(hits, voyage.rerank(question, [h.text for h in hits]), top)


_bge = None


def bge_scores(question: str, hits: list[Hit]) -> list[float]:
    global _bge
    if _bge is None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as e:
            raise SystemExit("bge reranker needs: pip install -r requirements-local.txt") from e
        _bge = CrossEncoder(BGE_MODEL, max_length=512, device="cpu")
    return [float(s) for s in _bge.predict([(question, h.text) for h in hits])]


def rerank_bge(question: str, hits: list[Hit], top: int = TOP_K) -> list[Hit]:
    return apply_scores(hits, bge_scores(question, hits), top)


SKU_RE = re.compile(r"(?<![\w-])FT-[A-Z]{2,4}-\d{2}(?![\w-])", re.IGNORECASE)
_skus: dict[str, str] | None = None


def sku_names(conn) -> dict[str, str]:
    global _skus
    if _skus is None:
        rows = conn.execute("select text from chunks where id like 'prd:%:at-a-glance'").fetchall()
        _skus = {}
        for (text,) in rows:
            m = re.search(r"SKU:\s*(FT-[A-Z]+-\d+)", text)
            if m:
                _skus[m.group(1).upper()] = text.split(" > ", 1)[0].strip()
    return _skus


def expand_skus(question: str, names: dict[str, str]) -> str:
    found = []
    for m in SKU_RE.finditer(question):
        sku = m.group(0).upper()
        if sku in names and sku not in found:
            found.append(sku)
    if not found:
        return question
    return question + "\n\n" + " ".join(f"({sku} is the {names[sku]}.)" for sku in found)


def candidates(conn, query: str, query_vector: list[float], pool: int = POOL) -> list[Hit]:
    return rrf([vector_search(conn, query_vector), keyword_search(conn, query)], top=pool)


def is_ticket(chunk_id: str) -> bool:
    return chunk_id.startswith("tkt:")


def select(ranked: list[Hit], top: int = TOP_K, max_tickets: int | None = MAX_TICKETS) -> list[Hit]:
    if max_tickets is None:
        return ranked[:top]
    out, tickets = [], 0
    for h in ranked:
        if is_ticket(h.id):
            if tickets >= max_tickets:
                continue
            tickets += 1
        out.append(h)
        if len(out) == top:
            break
    return out


def retrieve(conn, question: str, reranker: str = "voyage") -> list[Hit]:
    query = expand_skus(question, sku_names(conn))
    qvec = voyage.embed([query], input_type="query")[0]
    pool = candidates(conn, query, qvec)
    if reranker == "voyage":
        ranked = rerank_voyage(query, pool, top=len(pool))
    elif reranker == "bge":
        ranked = rerank_bge(query, pool, top=len(pool))
    else:
        return pool[:TOP_K]
    return select(ranked)
