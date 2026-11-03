# Reproducible synthetic evaluation

Generated: 2026-11-03T06:00:36.111212+00:00

These are measured synthetic regression results, not production accuracy claims.

| Method | Status | Pair precision | Pair recall | Pair F1 | FP | FN | Total seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| exact | completed | 1.000 | 0.500 | 0.667 | 0 | 4 | 0.015 |
| tfidf | completed | 0.833 | 0.625 | 0.714 | 1 | 3 | 0.053 |
| hybrid | completed | 1.000 | 1.000 | 1.000 | 0 | 0 | 43.713 |
| embeddings | not_installed | — | — | — | — | — | — |

Full pair errors, corpus matching, finding metrics, evidence checks, extraction metrics, coverage regressions and inference latency are in [latest.json](latest.json).

## Interpretation

- Tiny manually authored synthetic regression set, not a held-out production benchmark.
- Pairwise baseline TF-IDF fits the two compared texts; corpus matching fits both complete snapshots.
- Evidence validity is exact source/quote verification, not semantic entailment.
- Hybrid candidate retrieval inspects only a bounded lexical shortlist and may miss translations.

Real inference latency summary: `{"count": 29, "mean": 1.5767700793102417, "p50": 1.5258628999999928, "max": 3.2641404999994847}`.

Real DOCX extraction status: **completed**.
