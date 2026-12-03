# Case-study log

Facts the portfolio's case-study skill needs, recorded as the build produces them. Never fill a number here from memory: only from a recorded run.

## Fixed so far
- **Name and slug:** Support Reply Assistant, `support-reply-assistant`
- **Fictional business:** Fernhill Threads, a DTC apparel brand (US and Canada)
- **Relation to other work:** sits beside the Order Reconciliation approval flow; it does not replace it as the Roadmap v2 Phase 2 project
- **Started:** 2026-12-03
- **Test corpus (Phase 1, done 2026-12-03):** 12 policies, 25 product pages, 200 past tickets in 14 files, all written by hand; 3 tickets are labelled one-off exceptions (FT-10008, FT-10052, FT-10092)

## Still to collect
- [ ] Home card category
- [ ] The by-hand problem: how support replies are written today and what slips through
- [ ] Exact AI per step (Voyage embeddings, Voyage rerank, Claude drafting, Claude judge)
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
