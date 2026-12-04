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
- **Drafting (Phase 5, done 2026-12-03):** `src/draft.py` sends the top 5 reranked chunks to Claude Opus 5.5 (effort `high`) as separate documents with Citations on; Claude returns `DECISION: reply` (a cited customer email) or `DECISION: handoff` (a note for the agent). Served by FastAPI `POST /answer` (`src/app.py`) behind a shared `X-API-Key`; one request takes about 15 seconds. Judged by Claude Opus 5.5 (effort `high`, structured verdict) on the 40 tuning questions; 4 judge verdicts spot-checked by hand, all agreed (one lenient). Final tuning figures, after the fixes below: Correct 98%, Faithful 100%, Right refusal 100% (all 6 trick questions handed off), no must-not said, every reply cited. Tuning-set figures only; the held-out 20 have not been run.
- **What failed in Phase 5 and what was fixed:** prompt v1 forbade using tickets unless a policy agreed, so drafts left out standing facts that only tickets hold (Correct 80%). v2 allowed ticket facts but not ticket outcomes (Correct 90%), and then a draft stated one past customer's situation as this customer's (Faithful 95%); v3 fenced that off. Raising drafting effort from medium to high took Faithful from 92% to 98%. The exception tickets were in the sources for Q04, Q05 and Q42 and were never offered as policy. Remaining misses are mostly retrieval gaps (Q19, Q26, Q35), where the draft deferred or handed off rather than guessing. A rerank-score floor for automatic handoff was tested and left off: the gap between trick and answerable scores was too thin (0.6458 vs 0.7133).
- **Second round of fixes (Phase 5, 2026-12-03):** the six failures left after the first tuning were traced one by one. Retrieval changes: a SKU in the email is resolved to its product name and added to the query (Q35); the reranked pool grows from 30 to 50 (Q26's chunk was 26th in vector search and cut by the fusion); and the top 5 keeps at most 2 past tickets (Q16, and tickets crowding out policy in general). Full recall@5 went from 85% to 94% on the 34 answerable tuning questions. Prompt v4 prefers a policy or product page over a ticket when both cover a point (Q08, Q23). One tuning-set label was corrected: Q16's answer key needs the Edit order link, so its chunk became a required gold group. A cap of 1 ticket was also tried: it fixed Q19 but broke Q05 and Q29, so the cap is 2. Q19 is the one failure left: its claim-steps chunk still misses the top 5, and the draft says it does not have those details.
- **Workflow (Phase 6, built 2026-12-04, end-to-end run not yet done):** self-hosted n8n on the same PC calls the service on `127.0.0.1`; Gmail trigger, `/answer`, a Slack message with a Review button that opens an n8n form holding the draft (send as is, edit, or reject; 24 h limit), a threaded Gmail reply, or a Needs a person label. Every email is one row in a `runs` table: draft, sources, scores, drafting time, review action (approved unchanged / edited / rejected / handed off / timed out), similarity of the sent text to the draft, sent message ID. Only n8n's signed review links are published through a Cloudflare Tunnel; the editor and the service return 404 from outside. Tested so far: the service endpoints against Supabase (repeat email returns the stored draft; empty reply, second review and sending a handoff are refused; one live draft took 10.6 s). The n8n workflow itself has not run yet.
- **Stages (Phase 6 design):** Gmail poll and filter = fixed rule; retrieve + rerank = fixed rule around two AI models (Voyage embeddings, Voyage rerank-3); draft or handoff = AI step (Claude Opus 5.5); routing on the decision = fixed rule; review = person (send, edit or reject); send, label and log = fixed rule.
- **Known limit:** the corpus and the questions were written by the same person with Claude, so questions may fit the documents better than real emails would.

## Still to collect
- [ ] Home card category
- [ ] The by-hand problem: how support replies are written today and what slips through
- [x] Exact AI per step: embeddings = Voyage `voyage-4` (fixed in Phase 3); rerank = Voyage `rerank-3` (best in Phase 4 tuning runs); drafting = Claude Opus 5.5, effort high, Citations (fixed in Phase 5); judge = Claude Opus 5.5, effort high (fixed in Phase 5)
- [x] Every stage, tagged fixed rule / AI step / person (Phase 6 design, above)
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
| 2026-12-03 | Answers, prompt v1, effort medium | tune (40) | - | - | Correct 80%, Faithful 100%, Right refusal 95% |
| 2026-12-03 | Answers, prompt v2, effort medium | tune (40) | - | - | Correct 90%, Faithful 95%, Right refusal 95%; 1 must-not |
| 2026-12-03 | Answers, prompt v3, effort medium | tune (40) | - | - | Correct 90%, Faithful 92%, Right refusal 95%; 1 must-not |
| 2026-12-03 | Answers, prompt v3, effort high (kept) | tune (40) | - | - | Correct 88%, Faithful 98%, Right refusal 95%; no must-not |
| 2026-12-03 | E: SKU expansion, pool 50 + rerank-3, max 2 tickets | tune (34 answerable) | 100% | 0.936 | Full recall@5 94% (C re-scored with the corrected Q16 label: 85%); partial Q19 Q22 |
| 2026-12-03 | Answers, prompt v4, retrieval E, max 2 tickets (kept) | tune (40) | - | - | Correct 98%, Faithful 100%, Right refusal 100%; only Q19 fails |
| 2026-12-03 | Answers, prompt v4, retrieval E, max 1 ticket | tune (40) | - | - | Correct 95%, Faithful 100%, Right refusal 100%; Q05 Q29 fail |
