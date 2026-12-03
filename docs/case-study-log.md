# Case-study log

Facts the portfolio's case-study skill needs, recorded as the build produces them. Never fill a number here from memory: only from a recorded run.

## Fixed so far
- **Name and slug:** Support Reply Assistant, `support-reply-assistant`
- **Fictional business:** Fernhill Threads, a DTC apparel brand (US and Canada)
- **Relation to other work:** sits beside the Order Reconciliation approval flow; it does not replace it as the Roadmap v2 Phase 2 project
- **Started:** 2026-12-03
- **Test corpus (Phase 1, done 2026-12-03):** 12 policies, 25 product pages, 200 past tickets in 14 files, all written by hand; 3 tickets are labelled one-off exceptions (FT-10008, FT-10052, FT-10092)

- **Chunking (Phase 2, fixed 2026-12-03):** one chunk per policy or product section, one per ticket, document title and heading on every chunk; 399 chunks (72 policy, 127 product, 200 ticket), 14 to 162 words each. Smaller than the plan's 300 to 500 tokens on purpose: merging sections would put look-alike facts (the 30-, 14- and 7-day windows) in the same chunk.
- **Known-answer set (Phase 2, done 2026-12-03):** 60 questions (40 direct, 10 paraphrased, 10 trick), each labelled with gold chunk IDs, expected facts and what the draft must not say; 6 multi-part questions and 3 exception tests. Split 40 tuning / 20 held out by a seeded, stratified draw (seed 20261203), not by hand. Held out: Q03, Q06, Q09, Q12, Q18, Q20, Q21, Q24, Q28, Q36, Q37, Q39, Q40, Q43, Q47, Q48, Q53, Q55, Q57, Q59.
- **Indexing (Phase 3, done 2026-12-03):** all 399 chunks embedded with Voyage `voyage-4` (1024 dims, `input_type=document`) into a Supabase Postgres `chunks` table with an HNSW cosine index and a generated English full-text column (GIN). `src/index.py` re-runs without re-embedding unchanged chunks; this was exercised for real when the first run hit Voyage's rate limit at 256 chunks and the second run skipped those 256. Connects through Supabase's transaction pooler (port 6543): the direct host is IPv6-only and the session pooler dropped connections from this network.
- **Embedding cost note:** the corpus is about 37K tokens. Without a payment method on file, Voyage limits an account to 3 requests a minute and a small token budget per minute, so batches were cut to 16 chunks; a full re-index takes about 10 minutes.
- **Retrieval (Phase 4, done 2026-12-03):** `src/retrieve.py` (vector, any-word keyword, RRF, two rerankers) and `eval/eval.py`. On the 34 answerable tuning questions, Voyage `rerank-3` over the hybrid top 30 had the best Full recall@5 (88%, against 76% for vector only); hybrid without a reranker was slightly worse than vector only (74%), and the local bge reranker was worst (71%). Recall@5 was 100% for every run because past tickets that restate a policy count as hits, so it does not separate the runs. Tuning-set figures only; the held-out 20 have not been run.
- **What failed in Phase 4:** past tickets crowd the policy chunk out of the top 5 (200 tickets against 72 policy chunks, and tickets are worded like customer emails). Postgres `ts_rank` has no word-rarity weighting, so the any-word keyword list is noisy and pulled hybrid below vector only. Two questions (Q26, Q35) have a gold chunk outside the 30 candidates, so no reranker can fix them. The exception tickets FT-10008 and FT-10052 and the look-alike ticket FT-10045 reach the top 5 in every run, so the drafting prompt must not treat tickets as policy.
- **Known limit:** the corpus and the questions were written by the same person with Claude, so questions may fit the documents better than real emails would.

## Still to collect
- [ ] Home card category
- [ ] The by-hand problem: how support replies are written today and what slips through
- [ ] Exact AI per step: embeddings = Voyage `voyage-4` (fixed in Phase 3); rerank = Voyage `rerank-3` (best in Phase 4 tuning runs); still to fix: Claude drafting, Claude judge
- [ ] Every stage, tagged fixed rule / AI step / person
- [ ] Each test run's numbers, what failed, what was fixed; which figures were measured after tuning
- [ ] Each claim and the test behind it
- [ ] Limits
- [ ] Rough estimate inputs: minutes per reply by hand x emails per week
- [ ] Loom share ID, cropped screenshots
- [ ] Price tier

## Run log
| Date | Run | Set | Recall@5 | MRR | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-12-03 | A: vector only | tune (34 answerable) | 100% | 0.963 | Full recall@5 76% |
| 2026-12-03 | B: hybrid, RRF | tune (34 answerable) | 100% | 0.919 | Full recall@5 74%; keyword list noisy (no IDF in ts_rank) |
| 2026-12-03 | C: hybrid + Voyage rerank-3 | tune (34 answerable) | 100% | 0.936 | Full recall@5 88%; misses Q19 Q22 Q26 Q35 |
| 2026-12-03 | D: hybrid + bge-reranker-v2-m3 | tune (34 answerable) | 100% | 0.887 | Full recall@5 71% |
