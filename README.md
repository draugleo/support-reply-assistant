# Support Reply Assistant

A support-reply assistant for a small e-commerce store. For each customer email it retrieves the right policy, product page or past ticket, drafts a reply with Claude that cites its sources, and waits for a person to approve it in Slack. When no source answers the question, it routes the email to a person instead of guessing.

Portfolio project for a fictional business: **Fernhill Threads**, a direct-to-consumer apparel brand. All documents, tickets and questions in this repo are test data.

## How it works

1. **Indexing**: store documents are chunked by heading, embedded with Voyage AI and stored in Postgres (pgvector + full-text index).
2. **Question path**: a new email triggers n8n, which calls the Python service. The service runs hybrid search (vector + keyword, fused with RRF), reranks the top 30 chunks down to 5, and has Claude draft a cited reply or a handoff.
3. **Approval**: the draft goes to Slack with Approve, Edit and Reject. Nothing is sent without a person's approval.
4. **Evaluation**: `eval/` holds a known-answer set of labelled questions. The eval script runs the same retrieval and drafting code and reports Recall@5, MRR and judge-graded answer quality.

## Repo layout

| Path | Contents |
| --- | --- |
| `corpus/policies/` | Store policies (returns, shipping, warranty and so on) |
| `corpus/products/` | Product pages |
| `corpus/tickets/` | Past resolved support tickets |
| `eval/` | Known-answer set and eval results |
| `src/` | Python service: indexing, retrieval, reranking, drafting |
| `docs/` | Test-data notes and the case-study log |

## Status

Phase 1 of 7 (test data) is done: 12 policies, 25 product pages and 200 past tickets. Next is Phase 2, the known-answer set.
