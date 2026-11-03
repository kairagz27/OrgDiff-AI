# Portfolio v1 measured evaluation

Generated: 2026-11-03T06:52:21.086717+00:00. Dataset 1.0.1; status **passed**.

Synthetic family-disjoint challenge; selective metrics below exclude explicit abstentions and must be read with coverage. Ambiguous null labels are never binary negatives.

| Method | Split | Binary eligible | Answered | Coverage | Equivalence P / R / F1 | Conflict F1 | Ambiguous review |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| normalized_exact | development | 18 | 18 | 1.000 | 0.000 / 0.000 / 0.000 | not supported | 0/6 |
| normalized_exact | test | 54 | 54 | 1.000 | 0.000 / 0.000 / 0.000 | not supported | 0/18 |
| tfidf_transductive_given_pair | development | 18 | 18 | 1.000 | 0.000 / 0.000 / 0.000 | not supported | 0/6 |
| tfidf_transductive_given_pair | test | 54 | 54 | 1.000 | 0.000 / 0.000 / 0.000 | not supported | 0/18 |
| tfidf_frozen_development | development | 18 | 18 | 1.000 | 0.000 / 0.000 / 0.000 | not supported | 0/6 |
| tfidf_frozen_development | test | 54 | 54 | 1.000 | 0.160 / 0.222 / 0.186 | not supported | 0/18 |
| qwen_given_pair | development | 18 | 18 | 1.000 | 0.750 / 1.000 / 0.857 | 0.000 | 0/6 |
| qwen_given_pair | test | 54 | 54 | 1.000 | 0.562 / 1.000 / 0.720 | 0.000 | 0/18 |
| production_singleton_cached | development | 18 | 18 | 1.000 | 0.750 / 1.000 / 0.857 | 0.000 | 0/6 |
| production_singleton_cached | test | 54 | 54 | 1.000 | 0.562 / 1.000 / 0.720 | 0.000 | 0/18 |

## Production retrieval probe

Status: **completed**.
Positive target selected: **13/18**. Abstained/uncompleted: **0**. Ambiguous distractor selected: **0**. Other distractor selected: **5**.

Only the authored equivalent pair independently labels its positive target. Other constructed cross-pairs are distractor probes, not independently labeled equivalence decisions; this is not full organization-diff accuracy.

Per-example predictions/errors, exact denominators, language/category breakdowns, source/dataset checksums, timing and hashed prompt audit are in the adjacent JSON report. No result is a production accuracy claim.

## Limits

- AI-assisted synthetic author labels, with an AI second review; no independent human/native-speaker validation.
- Family-correlated challenge cases; 96 pairs are not 96 independent real-company observations.
- No production accuracy, calibrated confidence, extraction accuracy or general multilingual coverage is established.
- Unknown pretraining contamination cannot be excluded.
- Test outputs are visible after this run; a future tuned rerun is not a fresh holdout.

Actual inference latency (seconds): `{"count": 122, "mean": 2.0374480540983506, "p50": 1.676610349999919, "max": 5.09884779999993}`.
