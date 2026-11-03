# Reproducible synthetic evaluation

Generated: 2026-11-03T06:12:06.644093+00:00

These are measured synthetic regression results, not production accuracy claims.

| Method | Status | Pair precision | Pair recall | Pair F1 | FP | FN | Total seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| exact | completed | 1.000 | 0.500 | 0.667 | 0 | 4 | 0.014 |
| tfidf | completed | 0.833 | 0.625 | 0.714 | 1 | 3 | 0.051 |
| hybrid | completed | 1.000 | 1.000 | 1.000 | 0 | 0 | 42.045 |
| embeddings | not_installed | — | — | — | — | — | — |

Full pair errors, corpus matching, finding metrics, evidence checks, extraction metrics, coverage regressions and inference latency are in [latest.json](latest.json).

## Interpretation

- Tiny manually authored synthetic regression set, not a held-out production benchmark.
- Pairwise baseline TF-IDF fits the two compared texts; corpus matching fits both complete snapshots.
- Evidence validity is exact source/quote verification, not semantic entailment.
- Hybrid candidate retrieval inspects only a bounded lexical shortlist and may miss translations.

Real inference latency summary: `{"count": 27, "mean": 1.6385390222224117, "p50": 1.5864789000006567, "max": 2.7272516000002724}`.

Real DOCX extraction status: **completed**.
