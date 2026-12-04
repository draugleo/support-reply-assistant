create table if not exists runs (
    id               uuid primary key default gen_random_uuid(),
    created_at       timestamptz not null default now(),
    gmail_message_id text unique,
    gmail_thread_id  text,
    sender           text,
    subject          text not null default '',
    body             text not null,
    decision         text not null check (decision in ('reply', 'handoff')),
    draft            text not null,
    reason           text not null default '',
    top_score        real,
    latency_ms       integer not null,
    result           jsonb not null,
    review_action    text check (review_action in ('approved', 'edited', 'rejected', 'handed_off', 'timed_out')),
    final_text       text,
    edit_similarity  real,
    reviewer         text,
    review_note      text,
    reviewed_at      timestamptz,
    sent_message_id  text,
    sent_at          timestamptz
);

create index if not exists runs_created_at on runs (created_at desc);
