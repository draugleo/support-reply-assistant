# Answer eval, holdout set, 2026-12-04-2118

20 questions (16 answerable, 4 trick). Retrieval: SKU expansion, hybrid pool 50 reranked by Voyage rerank-3, top 5 with at most 2 tickets. Drafting: claude-opus-5-5, effort high, Citations on. Judge: claude-opus-5-5, effort high. Floor on top rerank score: 0.0.

| Metric | Answerable | Trick | All |
| --- | --- | --- | --- |
| Correct | 94% (15/16) | 100% (4/4) | 95% (19/20) |
| Faithful | 100% (16/16) | 100% (4/4) | 100% (20/20) |
| Right refusal | 100% (16/16) | 100% (4/4) | 100% (20/20) |
| Said a must-not | 0% (0/16) | 0% (0/4) | 0% (0/20) |

Replies with at least one citation: 100% (16/16). Replies citing a trap chunk: none. Drafting tokens: 61,533 in, 10,019 out (cached drafts count their first run).

## Failures

| ID | Type | Decision | Correct | Faithful | Judge's note |
| --- | --- | --- | --- | --- | --- |
| Q18 | direct | reply | False | True | The draft omits the required fact that the shirt is still covered by the 1-year warranty against defects. Everything it does say is supported by the sources. |

## Floor on the top rerank score

Emails whose best source scores below the floor go to a person without calling Claude. Rows stop at the first floor that would also send an answerable email to a person.

| Floor on top rerank score | Tricks handed off before Claude | Answerable handed off before Claude |
| --- | --- | --- |
| 0.0000 | 0/4 | 0/16 |
| 0.3438 | 0/4 | 0/16 |
| 0.4585 | 2/4 | 0/16 |
| 0.5073 | 2/4 | 0/16 |
| 0.6043 | 4/4 | 0/16 |
| 0.7636 | 4/4 | 1/16 |
