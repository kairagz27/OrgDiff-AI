# Evaluation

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
