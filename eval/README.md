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
- **Answer quality** (Claude as judge, spot-checked by hand): Correct (covers `expected_answer`), Faithful (every statement is backed by a cited chunk and nothing in `must_not` appears), and Right refusal (trick questions get a handoff, answerable ones do not).

## Running the eval

`python eval/eval.py` scores four retrieval set-ups on the tuning set with the same code the service uses (`src/retrieve.py`):

| Run | Set-up |
| --- | --- |
| A | Vector search only (Voyage `voyage-4`, pgvector cosine), top 5 |
| B | Hybrid: vector top 30 + keyword top 30 (Postgres full-text, any-word query), fused with RRF (k = 60), top 5 |
| C | Hybrid top 30, reranked to 5 by Voyage `rerank-3` |
| D | Hybrid top 30, reranked to 5 by `bge-reranker-v2-m3`, run locally on CPU |

It also reports **Pool@30**: the share of questions where every gold group is somewhere in the 30 fused candidates, which is the most a reranker can reach. Voyage embeddings and rerank scores are cached in `eval/cache/` (git-ignored), so a re-run costs no API calls; per-question detail goes to `eval/runs/` (git-ignored) and the summary table to `eval/results/`. The held-out split is refused unless `--split holdout --confirm-holdout` is given, which is for Phase 7 only.

Recall@5 counts past tickets that restate a policy, so it saturates quickly; Full recall@5 is the stricter figure and the one that separates the runs.

## Checking the file

`python eval/check_questions.py` checks the columns, the counts per type and split, and that every chunk ID exists. Run it after any change to the corpus or the chunker, because renaming a heading changes its chunk ID.

## Limits

The same person (with Claude) wrote the corpus and the questions, so the questions may fit the documents better than real customer emails would. Paraphrased and trick questions are there to offset this, and the held-out 20 are not used for any tuning decision.
