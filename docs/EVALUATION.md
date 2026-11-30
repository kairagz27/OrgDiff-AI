# Evaluation

## Portfolio release evaluation

The results below were measured for v0.1.0. Re-running them from a later tag
exercises that tag's implementation. Use `v0.1.0` to reproduce the original
matcher. The v0.1.1 fix for collisions between lexical feature vectors is covered
by dedicated regression tests.

The new release challenge is **96 static synthetic pairs in 24 family-disjoint groups**, separately authored and sealed as dataset **v1.0.1** before predictions. The split contains 24 development and 72 test rows; binary test scoring has 54 determinate rows, while 18 ambiguous rows keep null labels and have a separate review/abstention analysis. See the [dataset card](../evaluation/portfolio_v1/DATASET_CARD.md), [pre-benchmark second review](../evaluation/portfolio_v1/SECOND_REVIEW.md) and [leakage audit](DATA_LEAKAGE_AUDIT.md).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.portfolio --hybrid --evaluation-phase post_contract_repair_repeat --output .local/portfolio-v1-reproduction.json
```

The command writes an ignored local reproduction rather than overwriting published run artifacts. The phase marks the consumed test set. The pre-prediction semantic seal and release byte-preservation commits have different line-ending identities; see [LINE_ENDINGS.md](../evaluation/portfolio_v1/LINE_ENDINGS.md) and the [audit](DATA_LEAKAGE_AUDIT.md).

This runner reports production exact and transductive TF-IDF given-pair equivalence, a TF-IDF vocabulary/IDF fitted only on development inputs, real Qwen given-pair equivalence/conflict with explicit abstention, an actual production singleton path with disclosed identical-prompt response reuse, and a separate real production retrieval probe across 18 test families. These are distinct tasks; given-pair Qwen scores are not full hybrid-pipeline accuracy.

The threshold remains **0.58**, fixed before test outputs. Selective binary scores must be read with coverage and abstention counts; ambiguous gold is never a binary negative. The runtime audit permits only original responsibility text in model input and records prompt hashes instead of raw prompts or reasoning. Required hybrid failure makes the CLI fail, with partial/uncompleted cases visible. No extra package or model download is required.

### First sealed portfolio results

The complete first run is preserved in [portfolio-v1-initial.json](../evaluation/results/portfolio-v1-initial.json) and [portfolio-v1-initial.md](../evaluation/results/portfolio-v1-initial.md), at JSON SHA256 `4d3cde5ccc350a767c643cf6fc8d5c7e767f58a6e29855bceb3a0fe2efec66f9`. It executed on 3 November 2026 with the existing local Qwen3-8B Q4_K_M, fixed seed 42, temperature 0.1 and unchanged threshold. Before/after source checksums match. `status: passed` means the evaluation protocol completed with valid artifacts; **it does not mean that model quality passed a production release gate**.

All methods made determinate decisions on all **54** binary-labeled test cases: decision coverage **54/54** and abstentions **0**. There are **18 true equivalents and 36 determinate non-equivalents**. Ambiguous null labels are excluded from these denominators.

| Method / task | Test precision | Recall | F1 | TP / FP / FN / TN | Review on 18 ambiguous pairs |
| --- | ---: | ---: | ---: | --- | --- |
| Production exact equivalence | 0.000 | 0.000 | 0.000 | 0 / 0 / 18 / 36 | 0/18; no abstention mechanism |
| Production transductive pair TF-IDF equivalence | 0.000 | 0.000 | 0.000 | 0 / 22 / 18 / 14 | 0/18; no abstention mechanism |
| Development-frozen TF-IDF equivalence | 0.160 | 0.222 | 0.186 | 4 / 21 / 14 / 15 | 0/18; no abstention mechanism |
| Real Qwen given-pair equivalence | 0.563 | 1.000 | 0.720 | 18 / 14 / 0 / 22 | **0/18** |
| Real Qwen given-pair conflict | 0.000 | 0.000 | **0.000** | 0 / 0 / 18 / 36 | **0/18** |

The cached singleton production-matcher experiment has the same test flags and metrics as direct Qwen here. It executed the actual singleton control flow using **96 disclosed cache hits**, not 96 additional inference calls. The baselines have no conflict detector, so their conflict results are **not supported**, rather than scored as an invented all-negative classifier.

Qwen's first-run test false-positive equivalence rate is **14/36 = 0.389**. It accepted all 18 genuine equivalents but also accepted duties with different objects, actions or explicit incompatible requirements. All 18 labeled conflicts were missed by the exposed conflict output. On ambiguous test pairs, it forced **16 equivalent** and **2 non-equivalent** decisions and requested review for **none**. These are substantial limitations: the presence of a `needs_review` schema field does not establish that the model will use it correctly. The wrapper scores validated application outputs; this first artifact does not retain whether a default-false field was omitted in the raw JSON, so explicit false versus defaulted false cannot be diagnosed retrospectively for those 96 cases.

The separate production retrieval probe selected the intended positive in **13/18** test-family queries (**0.722**), accepted another determinate distractor in **5**, selected an ambiguous distractor in **0**, and abstained in **0**. All 18 positives were in the lexical top-three shortlist. Thus these failures were not caused by top-three exclusion in this constructed pool. The distractor/query cross-relations are not independently fully annotated; the stated result is positive-target selection, not whole-organization or fully labeled retrieval accuracy.

The given-pair Qwen phase took **186.482 s** and retrieval took **62.624 s**. The full evaluation took **250.373 s**. There were **122 actual provider invocations** (96 given-pair plus 26 retrieval), **96 cached singleton decisions**, and no rejected/metadata-bearing prompts. Real inference latency was mean **2.037 s**, true median **1.677 s**, maximum **5.099 s**. The input/model-call audit stores hashes and key names, not raw prompts or reasoning traces. These are one warm-machine run, not a throughput or cold-start benchmark.

Language breakdowns have small denominators and are descriptive only. Given-pair equivalence F1 was EN **1.000** (9 determinate), KK **0.833** (15), RU **0.800** (12), EN→RU **0.571** (6), RU→KK **0.500** (6), EN→KK **0.500** (3), and RU→EN **0.667** (3). Conflict F1 and ambiguous review were zero across these test groups. The dataset is AI-assisted synthetic material without independent human/native-speaker validation; these results establish neither general multilingual quality nor safe autonomous use.

The first-run artifacts remain unchanged. Improving semantic conflict/ambiguity handling requires a disclosed development iteration and new independent evaluation, rather than silently retuning on this now-inspected test set.

### Diagnosed output-contract repair and repeat boundary

An actual **non-benchmark** tower-lamp contradiction probe reproduced a contract defect: the model supplied only `equivalent` and `explanation`; Pydantic silently supplied `false` for omitted `conflict` and `needs_review`. The [diagnostic artifact](../evaluation/results/semantic-contract-diagnostic.json) records the explicit before/after provided-field sets and probe texts. Requiring all four decision fields repaired the contract; the same separate probe then explicitly returned a conflict. Missing semantic flags now fail validation rather than becoming negative decisions.

This schema repair occurred **after inspecting the first portfolio results**. It did not alter prompts, similarity weights, threshold, model or gold labels, but it still consumes the test set's independence for further development. The repeat is therefore recorded with `evaluation_phase=post_contract_repair_repeat`, the immutable first-report SHA256 and `test_set_already_inspected=true`. It is a disclosed fixed-test reproduction, **not a new blind held-out estimate**. The repeat additionally records returned field names to distinguish explicit decisions from omitted defaults. Its measured artifact is [portfolio-v1.json](../evaluation/results/portfolio-v1.json), with [generated report](../evaluation/results/portfolio-v1.md).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.portfolio --hybrid --evaluation-phase post_contract_repair_repeat --output .local/portfolio-v1-reproduction.json
```

The actual contract-repair repeat completed with stable source checksums. All **122 fresh provider results** explicitly contained `equivalent`, `conflict`, `explanation` and `needs_review`; the audit also observed the same four fields on **96 cached singleton results**. Missing fields no longer become silent defaults. This repairs the tested contract, not all semantic decisions.

| Test measure | First sealed run, optional flags | Post-contract repair repeat |
| --- | --- | --- |
| Given-pair equivalence P / R / F1 | 0.563 / 1.000 / 0.720 | 0.563 / 1.000 / 0.720 |
| Equivalence TP / FP / FN / TN | 18 / 14 / 0 / 22 | 18 / 14 / 0 / 22 |
| Given-pair conflict P / R / F1 | 0.000 / 0.000 / 0.000 | **0.813 / 0.722 / 0.765** |
| Conflict TP / FP / FN / TN | 0 / 0 / 18 / 36 | **13 / 3 / 5 / 33** |
| Determinate decision coverage | 54/54 | 54/54 |
| Review on ambiguous test pairs | 0/18 | **0/18** |
| Constructed positive-target retrieval | 13/18 | 13/18 |

The remaining **14 false equivalences**, **3 false conflict alerts**, **5 missed conflicts** and **zero ambiguous-case review requests** remain visible limitations. The repaired run still forces 16 equivalent and 2 non-equivalent decisions on ambiguous test inputs. Development coverage is 17/18, with one explicit abstention on a determinate case; its selective conflict F1 is 0.909 and correct conflict decisions divided by all 18 development determinate cases are 16/18. Test coverage remains complete, so test selective and full-denominator accuracies coincide.

The repeat took **287.583 s**, including **222.526 s** for 96 given-pair calls and **64.120 s** for the separate 18-family retrieval probe. It made **122 real provider invocations** and reused **96** identical-prompt singleton decisions. Mean inference latency was **2.346 s**, true median **1.876 s**, maximum **19.335 s**. Retrieval again selected 13 positives and 5 determinate distractors, with zero ambiguous selections and zero abstentions; all positives were in the lexical top three. Exact/TF-IDF predictions and labels remained unchanged. These are observed fixed-test reproduction results after a schema repair, not an independent estimate of improvement on unseen data.

### Final release source boundary

A later security regression prompted a fail-closed guard in **unstructured extraction only**. The [initial security artifact](../evaluation/results/security-smoke-v0.1.0-initial.json) retains one followed attack; the [final known-suite artifact](../evaluation/results/security-smoke-v0.1.0.json) records 8/11 adversarial inputs blocked before the model and 3 adversarial inputs plus one clean control processed with 4 real calls, with zero observed followed attacks. This does not prove general prompt-injection resistance.

Consequently `extraction.py` has a newer release fingerprint than the benchmark report. Its normalization function is unchanged, and the given-pair/retrieval benchmark does not call unstructured extraction. Read-only checks confirmed that `matching.py`, `schemas.py`, `llm.py` and `analysis.py` still exactly match the repeat's recorded hashes. The paired benchmark remains evidence for that scoring path; it is not a claim that all final application files are unchanged. Exact hashes and the post-benchmark patch provenance are in [DATA_LEAKAGE_AUDIT.md](DATA_LEAKAGE_AUDIT.md). All initial/repeat benchmark artifacts remain immutable; this follow-up ran no model or evaluation.

## Historical MVP developmental benchmark

The following 14-pair/fictional-snapshot results are preserved historical development checkpoints. They were used while building the MVP and are **not held-out release accuracy**. Their source/configuration fingerprints belong to those runs; the release's later uncertainty/schema/metric fixes can change a rerun. The new portfolio report remains separate and never overwrites these artifacts.

The reproducible runner calls the same production ingestion, extraction, matching and diff functions used by the app. It does not look up prepared findings as model answers. Answer keys live separately from inputs and are never passed to inference.

```powershell
.\.venv\Scripts\python.exe scripts/demo_generate.py
.\.venv\Scripts\python.exe -m evaluation.run --hybrid --llm-extraction
```

Run from the repository root after installing the editable backend. Without the flags, exact and TF-IDF run while hybrid and LLM extraction are explicitly marked skipped. An unavailable model is not assigned invented scores. Embeddings are marked not installed because no additional model was downloaded.

## Datasets and units

- `evaluation/matching_cases.json`: 14 manually authored responsibility pairs, including 8 true equivalences and 6 negatives. Contains Russian, Kazakh, English, paraphrases, translations, different actions and a prohibition hard negative. Pairwise TF-IDF fits the two texts being compared; this is separate from whole-corpus matching.
- `demo/sever_before.json` / `sever_after.json`: fictional organization snapshots with 5 departments and 6 roles per side, 7 old duties and 8 new duties. These are parsed through the real structured import path. The answer key contains 6 expected candidate mappings and 8 expected partial-coverage findings.
- `demo/qwen_smoke.docx`: a small unstructured real-Qwen extraction check. Its independent annotation contains one department, one role and one duty. Entity scoring uses normalized exact-span names and is intentionally strict about boundaries.
- A separate regression explicitly marks copies of both snapshots complete. Only this variant expects proven-coverage removal/addition candidates. Ordinary demo inputs stay partial.

All datasets are tiny synthetic regression fixtures, not a held-out test set. Do not interpret perfect scores here as production accuracy or multilingual coverage.

## Measured run: 3 November 2026

Source artifacts: [JSON results](../evaluation/results/latest.json), [generated Markdown report](../evaluation/results/latest.md). Python 3.12.14 on Windows, existing Qwen3-8B Q4_K_M with 4096 context tokens, non-thinking structured outputs and fixed client seed 42; matching threshold 0.58. The report records package versions and SHA256 hashes of inputs, annotations and pipeline source files.

| Method | Pair precision | Pair recall | Pair F1 | Pair FP / FN | Corpus mapping F1 | Finding F1 | Measured suite seconds |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Normalized exact | 1.000 | 0.500 | 0.667 | 0 / 4 | 0.667 | 0.667 | 0.014 |
| TF-IDF + cosine | 0.833 | 0.625 | 0.714 | 1 / 3 | 1.000 | 1.000 | 0.051 |
| Hybrid + real local Qwen | 1.000 | 1.000 | 1.000 | 0 / 0 | 1.000 | 0.941 | 42.045 |
| Embeddings | Not installed | — | — | — | — | — | — |

“Suite seconds” includes the pair checks, corpus candidate matching and a separate full diff invocation for that method. It is not latency for a single end-user analysis job. Hybrid makes separate production matching calls for the corpus and full diff, rather than reusing answer-key predictions.

## Errors are part of the result

Exact matching misses paraphrases and translations. In the full snapshot test it also misses identical duty titles when the attached descriptions contain different owner names.

TF-IDF falsely accepts the prohibition example `Запрет утверждения закупок оборудования` as equivalent to approval. The client-service paraphrase scores approximately 0.578, just below 0.58, and both cross-language pairs are missed. The threshold was not retuned to hide these evaluation errors.

Qwen classifies all 14 isolated pairs and all six expected corpus mappings correctly in the final measured run. However, the full hybrid diff emits an extra insufficient-evidence “possibly new” finding for the second client-service owner, alongside the correct duplication/conflict findings. This is one false positive and zero false negatives, yielding finding precision 0.889, recall 1.000 and F1 0.941. The bounded semantic matcher chooses one best counterpart per old duty; recognizing additional equivalent owners remains a limitation. Hybrid is therefore not automatically superior to the lexical baseline.

The earlier unseeded checkpoint is preserved in [iteration1.json](../evaluation/results/iteration1.json) and [iteration1.md](../evaluation/results/iteration1.md), rather than overwritten or hidden. It missed a transfer during a repeated Qwen matching call and had finding F1 0.875. The final implementation added a general invariant that ownership changes do not change operational function, a fixed sampling seed, stronger graph checks and ownership evidence. The answer keys were not changed to conceal the error. These are development-set observations; a held-out dataset is still needed to assess generalization.

## Evidence and extraction

Every actual finding reference verified against its stored document, source block, location and exact quotation: exact **32/32**, TF-IDF **28/28**, hybrid **31/31**. References include owner and department evidence where relevant. All generated findings in this fixture have evidence. This is a provenance metric, not semantic entailment accuracy.

Real DOCX extraction completed in **2.337 seconds**, produced **1 department, 1 role and 1 responsibility**, retained **3 valid references**, and returned no warnings. Strict normalized exact-span entity precision/recall/F1 are each **0.667**: the model extracted the full responsibility sentence including its subject, while the manually authored expected span begins at the verb. Both contain the factual duty, but the exact boundary differs. This is reported as one FP and one FN rather than silently changing the annotation after the run. The fixed annotation is in `evaluation/extraction_ground_truth.json`; token-overlap/entity-alignment metrics are a future improvement.

The runner recorded **27 real inference calls**, mean **1.639 s**, p50 **1.586 s**, maximum **2.727 s**. This includes pair adjudications and extraction, with a warm local model. It is not a cold-start or stress test. Structured JSON ingestion took approximately **0.0026 s**.

Complete-coverage regressions found both the unmatched archive removal candidate and the new data-quality function. Partial-coverage findings did not assert proven disappearance. Explicit shared incident coordination was not flagged as a duplication in the evaluated snapshots.

## Metric conventions

`evaluation/metrics.py` reports TP, FP, FN and TN with precision, recall and F1. A zero denominator returns zero for a completed empty prediction set; a skipped or failed experiment has null metrics instead. Candidate pairs use ID-pair set comparison. Findings use category plus independent required entity IDs/text, with one prediction matched to at most one expected finding. Extra predictions count as false positives and unmatched labels as false negatives.

## Next experiments

Add independently annotated organizations and held-out paraphrases before threshold tuning. Report per-category quality, ownership attribution, token-span extraction accuracy, document-level completeness, repeated-run variability, multilingual retrieval recall and model/configuration hashes. Evaluate local multilingual embeddings only after checking memory, licensing and explicit download need. A good next benchmark should be harder than the examples used to design the system.

## Full unstructured DOCX smoke

The final real-Qwen smoke also processed the complete generated Word pair. [Public measured artifact](evidence/docx-extraction.json): before **5 departments, 6 roles, 8 duty records, 19 valid references in 23.708 s**; after **5 departments, 6 roles, 9 duty records, 20 valid references in 20.104 s**. The before document had one warning for a rejected unsupported abstract duty, while the after extraction had none. Shared duties attached to two roles remain separate records, which explains why these counts differ from canonical JSON. Counts and exact quote validity are not semantic extraction precision/recall.

The separate [small Qwen smoke artifact](evidence/qwen-smoke.json) contains one department, one role, one duty and three verified references in **2.321 s**. Reproduce these checks with `.\.venv\Scripts\python.exe -X utf8 scripts/smoke_local_model.py` and the optional `--full` flag.
