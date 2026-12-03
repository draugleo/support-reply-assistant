create extension if not exists vector;

create table if not exists chunks (
    id          text primary key,
    doc_type    text not null check (doc_type in ('policy', 'product', 'ticket')),
    source      text not null,
    title       text not null,
    heading     text not null,
    text        text not null,
    words       integer not null,
    embed_model text not null,
    embed_hash  text not null,
    embedding   vector(1024) not null,
    tsv         tsvector generated always as (to_tsvector('english', text)) stored,
    indexed_at  timestamptz not null default now()
);

create index if not exists chunks_embedding_hnsw
    on chunks using hnsw (embedding vector_cosine_ops);

create index if not exists chunks_tsv_gin on chunks using gin (tsv);
