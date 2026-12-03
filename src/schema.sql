-- Chunk store for hybrid search. Applied by src/index.py; safe to run again.
-- The vector size must match EMBED_DIM in src/index.py.

create extension if not exists vector;

create table if not exists chunks (
    id          text primary key,          -- e.g. pol:returns-and-refunds:return-window
    doc_type    text not null check (doc_type in ('policy', 'product', 'ticket')),
    source      text not null,             -- corpus file, relative to the repo root
    title       text not null,
    heading     text not null,
    text        text not null,             -- what is embedded and shown to the drafter
    words       integer not null,
    embed_model text not null,
    embed_hash  text not null,             -- sha256 of model + dim + text; unchanged = no re-embed
    embedding   vector(1024) not null,
    tsv         tsvector generated always as (to_tsvector('english', text)) stored,
    indexed_at  timestamptz not null default now()
);

-- Vector half of hybrid search (cosine distance, <=> operator).
create index if not exists chunks_embedding_hnsw
    on chunks using hnsw (embedding vector_cosine_ops);

-- Keyword half of hybrid search.
create index if not exists chunks_tsv_gin on chunks using gin (tsv);
