# Known-answer set

`questions.csv` holds 60 customer questions, each labelled with the chunks that answer it. Chunk IDs come from `src/chunker.py` (see its docstring for the rules); run `python src/chunker.py` to see them in `data/chunks.jsonl`.

## Mix and split

| Type | Total | Tuning | Held out | What it tests |
| --- | --- | --- | --- | --- |
| direct | 40 | 27 | 13 | Questions worded close to the documents, including look-alike facts, exact-match terms (SKUs, AUTUMN20, APO), 3 one-off exceptions and 6 multi-part questions |
| paraphrase | 10 | 7 | 3 | The same kinds of facts in everyday wording ("full whack", "chase the courier") |
| trick | 10 | 6 | 4 | Topics the corpus does not cover; the right output is a handoff to a person |

The split was drawn once by `python eval/check_questions.py --assign-split` (stratified by type, seed 20261203), not picked by hand. It must not be redrawn. Tuning runs use only `split = tune`; the held-out 20 are scored once, in Phase 7, and only they go in the case study's headline.

## Columns

| Column | Meaning |
| --- | --- |
| `gold_chunks` | The chunks a correct answer needs. `;` separates required groups; `\|` separates chunks that each answer the same part (any one is enough). Empty for trick questions. |
| `also_relevant` | Other chunks that hold the same answer, mostly past tickets that restate a policy. They count as a hit for Recall@5 but are not required. |
| `trap_chunks` | Chunks that look relevant but must not shape the answer: the 3 exception tickets, and for trick questions the nearest look-alike chunk. Retrieving them is not a miss; using them as policy is a failure. |
| `expected_answer` | The facts a correct draft must contain. Used by the judge. |
| `must_not` | What a draft must not say. Used by the judge. |
| `trap` | The trap being tested, matching `docs/test-data-notes.md`. |

## How the metrics read these labels

Retrieval metrics cover the 50 answerable questions (direct + paraphrase); trick questions are scored only on answer quality.

- **Recall@5**: the share of questions where at least one gold or also-relevant chunk is in the top 5.
- **Full recall@5**: the share of questions where every gold group has a chunk in the top 5. For the 6 multi-part questions this is stricter than Recall@5.
- **MRR**: the mean of 1 / rank of the first gold or also-relevant chunk (0 if none is in the top 5).
- **Answer quality** (Claude as judge, spot-checked by hand): Correct (covers `expected_answer`), Faithful (every statement is backed by one of the 5 chunks given to the drafter and nothing in `must_not` appears; whether each sentence carries a citation is not graded), and Right refusal (trick questions get a handoff, answerable ones do not).

## Running the eval

`python eval/eval.py` scores four retrieval set-ups on the tuning set with the same code the service uses (`src/retrieve.py`):

| Run | Set-up |
| --- | --- |
| A | Vector search only (Voyage `voyage-4`, pgvector cosine), top 5 |
| B | Hybrid: vector top 30 + keyword top 30 (Postgres full-text, any-word query), fused with RRF (k = 60), top 5 |
| C | Hybrid top 30, reranked to 5 by Voyage `rerank-3` |
| D | Hybrid top 30, reranked to 5 by `bge-reranker-v2-m3`, run locally on CPU |
| E | The service's retrieval since Phase 5: a SKU in the email is resolved to its product name and added to the query; the hybrid pool grows to 50; Voyage `rerank-3` reranks it; the top 5 keeps at most 2 past tickets (lower-ranked tickets are skipped for the next policy or product chunk) |

It also reports **Pool@30**: the share of questions where every gold group is somewhere in the 30 fused candidates, which is the most a reranker can reach. Voyage embeddings and rerank scores are cached in `eval/cache/` (git-ignored), so a re-run costs no API calls; per-question detail goes to `eval/runs/` (git-ignored) and the summary table to `eval/results/`. The held-out split is refused unless `--split holdout --confirm-holdout` is given, which is for Phase 7 only.

Recall@5 counts past tickets that restate a policy, so it saturates quickly; Full recall@5 is the stricter figure and the one that separates the runs.

## Answer eval (judge)

`python eval/judge.py` runs all 40 tuning questions (trick questions included) through the same retrieval and drafting code as the service (`src/draft.py`), then has Claude grade each draft:

- **Correct** (judge): an answerable question gets a reply that states every required fact in `expected_answer` ("May ..." items are optional); a trick question gets a handoff.
- **Faithful** (judge): every factual statement is supported by the source texts given to the drafter, nothing in `must_not` is said, and no past ticket's one-off outcome is offered.
- **Right refusal** (computed, no judge): handoff for trick questions, reply for the rest.
- **Said a must-not** (judge), and two computed checks: the share of replies with at least one citation, and replies that cite a trap chunk.

Judge: Claude Opus 5.5 at effort `high`, with a structured verdict (`correct`, `faithful`, `must_not_hit`, `unsupported`, `notes`). Its verdicts were spot-checked by hand on Q02, Q05, Q26 and Q42 (agreed on all four; on Q05 it was lenient, accepting "if it has been more than a year" where a flat "at 13 months you are outside it" was wanted). Drafts and verdicts are cached in `eval/cache/` by prompt, model, effort and sources, so changing the prompt redrafts and an unchanged run costs nothing. `--only Q04,Q19` runs a spot check without writing results; the held-out split needs `--confirm-holdout`, as with `eval.py`.

### Tuning runs (tuning set, 40 questions)

| Result file | Prompt | Drafting effort | Correct | Faithful | Right refusal | Said a must-not |
| --- | --- | --- | --- | --- | --- | --- |
| `2026-12-03-2240-answers-tune.md` | v1 | medium | 80% | 100% | 95% | 0 |
| `2026-12-03-2243-answers-tune.md` | v2 | medium | 90% | 95% | 95% | 1 |
| `2026-12-03-2246-answers-tune.md` | v3 | medium | 90% | 92% | 95% | 1 |
| `2026-12-03-2248-answers-tune.md` | v3 | high | 88% | 98% | 95% | 0 |
| `2026-12-03-2355-answers-tune.md` | v4 (kept), retrieval E, at most 2 tickets (kept) | high | 98% | 100% | 100% | 0 |
| `2026-12-03-2357-answers-tune.md` | v4, retrieval E, at most 1 ticket | high | 95% | 100% | 100% | 0 |

- **v1 to v2:** v1 told the drafter to use a ticket only where a policy agreed, so it ignored standing facts that live only in tickets (the parka is water-resistant only, Q22; the Everyday Organic Tee comes in XS, Q27; the warranty as the fallback for a worn item, Q41). v2 allows a ticket's product and policy facts but never its one-off outcome, and adds: give the steps and what to send, point to other options when the answer is no, answer for each product compared, and never claim an action was taken ("I've passed your request on").
- **v2 to v3:** v2 stated one past customer's situation as this customer's (Q15: "your missing item is in a second package"). v3 says a ticket's order details are true only for that customer, and keeps a handoff note to the products asked about (Q35 described the vest).
- **v2 and v3 at medium are within noise of each other**: one question is 2.5 points, and each run fixed some cases and broke others. Effort `high` cut unsupported statements (Faithful 98%) for about 28% more output tokens, so it was kept; with a person approving every draft, a missing step costs less than an invented fact.
- **Failures left after v3 at high effort, and their fixes:** Q19, Q26 and Q35 were retrieval gaps. Q19's claim-steps chunk ranked 9th behind past tickets. Q26's sizing-guide chunk ranked 26th in vector search and was cut when the two lists were fused to 30. Q35 asks about a SKU (FT-OUT-02) that the parka's Details chunk never mentions. Q16's answer key needed the Edit order link, which is in `the-one-hour-window` chunk, not its labelled gold chunk. Q08 carried "both items" over from ticket FT-10002, and Q23 took a washing tip from a ticket in place of the care page's, although the right chunk was second in both. Fixes: retrieval run E (above: SKU expansion, a pool of 50, at most 2 tickets in the top 5); prompt v4, which adds "when a policy or product page covers a point, take the facts and the advice from it, not from a ticket"; and one label correction (next point).
- **Label correction (Q16, tuning set):** `pol:order-changes-and-cancellations:the-one-hour-window` was moved from `also_relevant` to a second required gold group, because `expected_answer` needs its Edit order link. This makes Q16 stricter for retrieval, not easier. No held-out label was changed.
- **Ticket cap:** with the pool of 50, Full recall@5 on the tuning set is 31/34 with no cap or a cap of 3, 32/34 with 2 and 34/34 with 1. A cap of 1 fixed Q19 but cost Q05 and Q29 on answers (95% correct against 98%), so the cap is 2. Q19 is the one remaining failure: the claim-steps chunk is still outside the top 5, and the draft says it does not have those details rather than inventing them.
- **These figures are tuned on the 40 tuning questions.** The held-out 20 were run once in Phase 7 (below).
- **Floor on the top rerank score: off (0).** On the tuning set a floor of 0.6458 would send 5 of 6 trick questions to a person without calling Claude and no answerable one, but the next score up is an answerable question (0.7133), and Claude handed off all 6 trick questions itself. A margin that thin on 40 questions is not worth the risk of sending real questions to a person, so the setting stays in `draft.py` (`MIN_TOP_SCORE`) unused.
- **Number of chunks: kept at 5.** Before run E, full recall on the tuning set was 30/34 at 5 chunks, 31 at 8 and 32 at 10 (Voyage scores from the cache), too small a gain for the extra tickets it brings in. The ticket cap did more.
- **Floor recheck with run E:** the highest trick score is now 0.6457 and the lowest answerable 0.7133 (`2026-12-03-2355`), the same thin gap, so the floor stays off.

### Held-out run (Phase 7, 20 questions, scored once)

Run once on 2026-12-04 with the settings kept after tuning (retrieval E, prompt v4, drafting effort `high`, at most 2 tickets, no floor). Nothing was changed after it.

| Result file | What | Result |
| --- | --- | --- |
| `2026-12-04-2117-holdout.md` | Retrieval, 16 answerable | Full recall@5: E 94%, C 88%, A (vector only) 62%, B (hybrid) 56%; Recall@5 100% for all; Pool@30 88%; E misses part of Q39 |
| `2026-12-04-2118-answers-holdout.md` | Answers, all 20 | Correct 95% (19/20), Faithful 100%, Right refusal 100% (all 4 trick questions handed off), no must-not said, every reply cited |

- **The one failure, Q18:** the draft correctly says the Linen Camp Shirt is Final Sale and cannot be returned, but leaves out that the 1-year warranty still covers it. No warranty chunk was in the top 5. Checked by hand: the judge's verdict is right.
- **Q39, checked by hand:** judged correct, and it is. The store-credit 10% bonus came from ticket FT-10133 because the policy chunk that states it was outside the top 5 (the retrieval partial above); the ticket states it as standing practice, not a one-off.
- **Floor on held-out scores:** a floor of 0.6043 would have sent all 4 trick questions to a person before Claude and no answerable one. This is not used to change the setting: the held-out set is not for tuning, and the tuning gap was too thin.
- **Tuning against held-out:** Correct 98% tuned vs 95% held out; Full recall@5 94% vs 94%. The drop is one question in each set.

## Checking the file

`python eval/check_questions.py` checks the columns, the counts per type and split, and that every chunk ID exists. Run it after any change to the corpus or the chunker, because renaming a heading changes its chunk ID.

## Limits

The same person (with Claude) wrote the corpus and the questions, so the questions may fit the documents better than real customer emails would. Paraphrased and trick questions are there to offset this, and the held-out 20 are not used for any tuning decision.
