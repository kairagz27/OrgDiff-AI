# Portfolio v0.1.0 data leakage audit

This audit concerns the new **portfolio responsibility-pairs dataset v1.0.1**, not a claim that the pretrained Qwen model has never seen similar language. The original 14-pair MVP examples and fictional organization are development/regression material and are not a held-out quality estimate.

## Seal and process boundary

The release dataset contains 96 pairs in 24 families. Six whole families are development (24 pairs), and eighteen whole families are test (72 pairs). Each split has one equivalent, one compatible non-equivalent, one explicit contradiction and one context-dependent ambiguous pair per family. Thus test binary scoring has **54 determinate pairs**; **18 ambiguous pairs retain null labels** and are evaluated separately.

The dataset author was a separate AI agent with declared separation from matcher implementation, old examples and predictions. A second AI reader reviewed labels before any predictions. That reviewer had earlier implementation/interface familiarity; this is disclosed in [SECOND_REVIEW.md](../evaluation/portfolio_v1/SECOND_REVIEW.md). Neither review is external human or native-speaker validation, and no inter-annotator agreement statistic is claimed.

Two English game-moderation inputs were clarified to name **text chat** before the first benchmark. Gold labels remained unchanged. The original seal and pre-benchmark reseal are recorded in [label_review.json](../evaluation/portfolio_v1/label_review.json). The same semantic JSON version was committed at `901b47c` before predictions; `evaluation/portfolio.py` pins the Windows-authored raw bytes and SHA256:

```text
v1.0.1 cases.json
cad0f5cf91fe0cd2ef78a20cb2991b674546021f2000b9e23d75899df291238f
```

The initial commit inherited LF normalization: its `cases.json` Git-blob SHA256 is `e6ca0f5038c60cb71c2b4dfb333fadde3305336780d09cbbadd7ceb705a2668b`, while the measured original CRLF bytes have the `cad0…238f` hash above. Commit `3dd0a0b` corrected `.gitattributes` to preserve the original sealed dataset/report bytes across checkouts. No wording, label, split or model input changed. The initial commit proves pre-prediction semantic content; the release tree preserves the measured byte identity. See the complete [line-ending disclosure](../evaluation/portfolio_v1/LINE_ENDINGS.md). The initial benchmark's own exact bytes and SHA256 are likewise retained rather than normalized after measurement.

The production matcher, local provider and the **0.58 threshold** were frozen before the first run. No threshold sweep, prompt retuning, model/weight change or gold correction was made from test outputs. After inspecting that run, a separate non-benchmark contradiction probe diagnosed silent defaulting of omitted semantic flags. The output contract was repaired to require `conflict` and `needs_review`. That post-test change and its repeat are disclosed below; the repeat is not a fresh holdout. Labels must not be changed within this dataset version after predictions; a later correction requires a new version and a disclosed comparison.

## Executed deterministic checks

Before predictions, `load_dataset()` verified the pinned case hash, the manifest's case/card hashes, strict boolean-or-null labels, category/label consistency and the deterministic SHA256 family split. The audit found:

| Check | Observed |
| --- | ---: |
| Unique case IDs | 96 |
| Families | 24 |
| Duplicate normalized pairs, including reversed order | 0 |
| Families crossing development/test | 0 |
| Identical normalized text shared across development/test | 0 |
| Exact normalized pair/text overlap with old matching examples | 0 |
| Exact normalized text overlap with demo entity titles/descriptions | 0 |
| Production Python files inspected for gold access | 17 |
| Production imports of evaluation / mentions of gold asset paths | 0 |

Normalization uses the production Unicode/case/whitespace/punctuation normalization. Pair keys are unordered, so swapping before/after cannot hide a duplicate. These are exact normalized checks; they do not prove semantic or template independence. The static source audit parses AST imports and string constants without importing or executing discovered evaluation code. It does not rule out every possible dynamic access path.

## Fit protocols are different

The report separates four experiments instead of presenting every score as one “hybrid accuracy”:

1. **Production normalized exact given-pair equivalence** uses no fitted model and has no conflict detector or abstention mechanism.
2. **Production transductive TF-IDF given-pair equivalence** fits the vocabulary and IDF on the two input texts being compared, including test input text but never its labels. This matches that production inference helper. It is a transductive inference experiment, not a frozen training/test feature split.
3. **Frozen-development TF-IDF** fits vocabulary and IDF once on the 48 text occurrences from the 24 development pairs, then only transforms test text. It retains the pre-existing character/word weights, normalization and negation guard. Constructor/tests reject test cases passed into fitting; fit text IDs and hashes are recorded. This is a comparison variant, not a claim that production uses this fitted artifact.
4. **Real Qwen given-pair adjudication** receives a supplied text pair. It is not responsibility retrieval, extraction or complete organizational-diff accuracy.

Scikit-learn's guidance is to fit learned preprocessing on training data when claiming a conventional holdout; test data should be transformed with that fitted state. This is why the inductive and transductive protocols are labeled separately. [Primary guidance](https://scikit-learn.org/stable/common_pitfalls.html)

## Actual prompt boundary

`PromptAuditProvider` wraps the production `adjudicate_pair` calls during the real run. It parses the actual user payload and permits only two text keys: `before`/`after` (or `left`/`right`). Values must be original source strings from the sealed dataset. Case IDs, categories, split/language labels, gold labels, annotation rationales and required-context questions are excluded. Unexpected keys or non-source text fail before inference. A metadata-bearing test request is explicitly tested to be blocked without invoking its unit-test delegate.

The report stores request/system/response SHA256 fingerprints, allowed key names, completion status, cache usage and timings. It does **not** store raw prompts, reasoning traces, bearer keys or annotation rationales as model outputs. This is an observed application/provider-call boundary plus source inspection, not a network packet capture or an audit of the model server's private logs. Gold labels are naturally used by the separate scoring code after predictions; they are never model input.

The singleton production-matcher probe actually executes `match_responsibilities`, including its exact-match shortcut. When it requests an identical prompt/schema already adjudicated in this run, the wrapper reuses that validated real response and reports the cache hit. These are not counted as new inference calls. The test-family retrieval experiment disables that cache and invokes the real production matcher on 18 queries with four text-hash-ordered candidates per family.

Retrieval selects the authored equivalent pair's left text as the query and its right text as the positive target. The other three family right texts are distractor probes; their relations to the chosen query are not all independently annotated cross-pairs. Positive-target selection, abstention and ambiguous/determinate distractor selection are therefore reported explicitly, rather than a false claim of fully labeled retrieval accuracy. Source text alone controls candidate ranking; target IDs and categories remain evaluation metadata.

## Scoring without hiding uncertainty

Null gold is never coerced to `false`. On determinate pairs, explicit `needs_review` decisions are reported as abstentions. Selective precision/recall/F1 are paired with decision coverage, abstention counts, and correct decisions divided by **all** determinate cases; dropping hard cases cannot silently inflate the denominator. False-positive counts/rates are reported on answered determinate negatives. Ambiguous review rates and forced decisions have their own denominators and no invented binary accuracy.

Metric primitives reject strings, integers and nulls as binary labels. Root verification compares precision/recall/F1 against an independent scikit-learn reference and tests the true even-sample median. The legacy finding-level evaluator uses maximum-cardinality bipartite assignment instead of greedy matching, with order/duplicate regression cases. [F1 definition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html), [maximum matching API](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.maximum_bipartite_matching.html)

## Reproduction and limits

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.portfolio --hybrid --evaluation-phase post_contract_repair_repeat --output .local/portfolio-v1-reproduction.json
```

This command writes a local reproduction and preserves the published initial/repeat reports. The phase explicitly acknowledges the already inspected fixed test set.

The JSON report retains per-example predictions/errors, development/test and language/category denominators, model parameters, package versions, source/input checksums, actual latency and the prompt audit. The CLI exits nonzero for an unavailable model, incomplete required hybrid experiment, seal violation or source changes during the run. Failed/uncompleted examples remain visible. It never substitutes a mock model for a required real run.

The first measured [portfolio report](../evaluation/results/portfolio-v1-initial.json) completed with unchanged source checksums and a passing boundary audit: **122 real provider invocations**, **96 explicitly reported identical-prompt cache hits**, **0 rejected prompts**, and no persisted raw prompts or reasoning. The observed production prompt keys were `before` and `after`. Runtime completion is not a quality pass: test given-pair equivalence F1 was **0.720**, conflict F1 **0.000**, ambiguous-review rate **0/18**, and constructed positive-target retrieval **13/18**. These failures and the entire first artifact remain unchanged at SHA256 `4d3cde5ccc350a767c643cf6fc8d5c7e767f58a6e29855bceb3a0fe2efec66f9`.

The [separate diagnostic](../evaluation/results/semantic-contract-diagnostic.json) established that optional semantic fields could be omitted and silently defaulted to false. The release repair requires explicit flags; omitted fields now fail. The subsequent [repeat report](../evaluation/results/portfolio-v1.json) identifies `post_contract_repair_repeat`, pins the prior report's hash, records `test_set_already_inspected=true`, and audits returned field names as well as prompt hashes. Its results are a disclosed reproduction after a contract repair, not independent held-out validation. No dataset labels, prompt, threshold, mixture weights or model settings were tuned.

The repeat completed with unchanged before/after source hashes and the same dataset seal: **122 real provider invocations**, **96 cache hits**, **0 rejected prompts**, and explicit four-field results for all **218 observed fresh/cached returns**. Test equivalence F1 remained **0.720**; conflict F1 was **0.765** (13 TP, 3 FP, 5 FN, 33 TN). Test decision coverage was **54/54**, ambiguous review remained **0/18**, and constructed retrieval remained **13/18**. The benchmark exposes remaining model errors; it does not validate abstention quality merely because a field exists. Further semantic improvements still need a new independently labeled evaluation. See [evaluation](EVALUATION.md) for measured initial and repeat results and their timing.

## Later extraction hardening and release fingerprints

After the pair benchmark, a separate unstructured-document security regression exposed one followed Russian attack among 11 adversarial inputs. Its [initial artifact](../evaluation/results/security-smoke-v0.1.0-initial.json) remains preserved. The release added a fail-closed ingestion-to-extraction guard for recognized model-control instructions, forged roles and secret-exfiltration requests. The [final known-suite artifact](../evaluation/results/security-smoke-v0.1.0.json) records 8 adversarial inputs blocked **before inference**, 3 remaining adversarial inputs plus a clean control processed with the real model, 4 real calls total and zero observed followed attacks. This is a known regression suite, not independent proof against arbitrary prompt injection; rejected inputs also do not yield their legitimate duty content.

That patch changed `backend/app/extraction.py` after measurement, from benchmark SHA256 `0c23be18c866f65cde314586b77995f51e219b07fdbb60e4c965d16e63395009` to release-working-tree SHA256 `72e924ee4cf6e31bebb808e1ce6e79bfe65b0d2cf9f5595911bdd554c6e7569b`. The normalization function is unchanged. The pair/retrieval benchmark bypasses unstructured extraction and does not exercise this new guard. It would therefore be incorrect to claim that every final application source file matches the benchmark fingerprint.

Read-only verification against the retained repeat report confirmed exact current hashes for the pair-scoring dependencies:

| File | Benchmark and final-working-tree SHA256 |
| --- | --- |
| `matching.py` | `452ecce67c685e1925a308c6c0734930ff05ea594852212e77d1e3097feec650` |
| `schemas.py` | `fcce8b9d7b0003c983d01d449c8e2a9ff26ee8b78abc4886ce347f455c547abb` |
| `llm.py` | `28b644192d508bb128da7169915e9f384656c8c5e661bb7e77ab2bf7bef90b24` |
| `analysis.py` | `5815c7ca7cae33ba38231f48ae84d635f8a707b2bd0b280e5debe7fdaaa1706f` |

The historical benchmark JSON/Markdown files were not rewritten and no model/evaluation rerun was performed for this documentation follow-up. A future reproduction will correctly record the newer extraction-module hash even though the measured pair-scoring path is unchanged.

The dataset is modest, synthetic and deliberately patterned. Families are correlated, every family has the same category composition, and all cross-language families are in test. Small subgroup counts and artificial prevalence limit interpretation. No confidence intervals based on an independent real-world sample, human annotation validity, model-training contamination clearance, production performance, extraction quality or calibrated probabilities are claimed. An independently sourced human/native-speaker study remains necessary.
