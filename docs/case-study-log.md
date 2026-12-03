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
- **Known limit:** the corpus and the questions were written by the same person with Claude, so questions may fit the documents better than real emails would.

## Still to collect
- [ ] Home card category
- [ ] The by-hand problem: how support replies are written today and what slips through
- [ ] Exact AI per step: embeddings = Voyage `voyage-4` (fixed in Phase 3); still to fix: Voyage rerank model, Claude drafting, Claude judge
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
