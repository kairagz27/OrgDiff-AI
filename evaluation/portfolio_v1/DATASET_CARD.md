# Portfolio responsibility pairs v1.0.1

This is a new, static synthetic challenge set for the OrgDiff-AI portfolio release v0.1.0. It contains 96 individually authored pairs in 24 topical families: 72 pairs with determinate binary equivalence and conflict labels, plus 24 pairs whose labels are intentionally unresolved without additional context.

AI-assisted synthetic labels were authored by a separate agent. There has been no independent human or native-speaker validation. The author did not inspect the matching, extraction or analysis implementation, the old evaluation examples, the demonstration examples or any algorithm predictions/results while authoring and checking these labels. This is process separation from the implementation, not evidence of external annotation or population-level validity. Entities, identifiers and operating rules are fictional; the sentences are evaluation inputs, not operational advice.

## Files and schema

`cases.json` is UTF-8 JSON and is the versioned dataset. Its `cases` array has these fields:

| Field | Meaning |
| --- | --- |
| `id` | Unique stable case identifier. |
| `family_id` | Shared topical family; the split unit. |
| `split` | `development` or `test`. |
| `language` | `ru`, `kk`, `en`, or source-order codes for cross-language pairs. |
| `category` | `equivalent`, `non_equivalent`, `explicit_contradiction`, or `ambiguous`. |
| `left`, `right` | Responsibility texts; the only fields that should be passed to the decision model. |
| `gold_equivalent` | Boolean on determinate cases; `null` for ambiguous cases. |
| `gold_conflict` | Boolean on determinate cases; `null` for ambiguous cases. |
| `rationale` | Author's semantic justification; evaluation metadata, never model input. |
| `required_context` | Missing information needed to resolve an ambiguous pair; empty otherwise. |

`label_review.json` records the pre-benchmark author review, structural checks, seal time and SHA256 hashes of `cases.json` and this card. Its own SHA256 is supplied in the release handoff to avoid a self-referential hash.

## Annotation guide

Compare the operational duty, rather than matching words. Equivalent pairs require the same complete action set, object and scope. Scope includes explicit triggering conditions, timing/frequency, method, quantity and obligation strength. A department or actor change alone does not change the function. A duty assigned jointly to two actors can be equivalent to the same duty assigned to a team; this benchmark does not judge organizational ownership conflicts.

Compatible partial overlap is not full equivalence. For example, closing a hatch plus verifying that it is latched is not equivalent to closing it alone. An obligation is not equivalent to permission to perform the same act. A changed collection, identifier, recipient population, time or property can make otherwise similar texts non-equivalent.

Label conflict only when duties genuinely oppose each other for the same object and condition. Required versus forbidden action, and incompatible states required throughout the same interval, are explicit conflicts. Different actions, complementary stages or different objects do not by themselves create conflict. For example, placing barriers before a lift and removing them after it are compatible stages, not a contradiction.

If essential scope is omitted, do not infer that a generic duty necessarily means its detailed counterpart. Ambiguous pairs have `gold_equivalent: null` and `gold_conflict: null`; their questions in `required_context` document why. They are a review/abstention challenge, not binary negatives. Equivalence and conflict are separate outputs: a contradiction is non-equivalent and conflicting; a compatible non-equivalent pair is non-conflicting.

## Composition and split

Each of the 24 families contributes one equivalent pair, one compatible non-equivalent pair, one explicit contradiction and one ambiguous pair. Topics span collections, facilities, field work, manufacturing and recreation, including greenhouse pollination, observatory calibration, museum pest traps, seed storage, water sampling and film props. They avoid the known original finance/payroll/procurement/reporting/client-support topics.

| Stratum | Development | Test | Total |
| --- | ---: | ---: | ---: |
| Families | 6 | 18 | 24 |
| All pairs | 24 | 72 | 96 |
| Equivalent | 6 | 18 | 24 |
| Compatible non-equivalent | 6 | 18 | 24 |
| Explicit contradiction | 6 | 18 | 24 |
| Ambiguous, excluded from binary labels | 6 | 18 | 24 |
| Binary-scored pairs per task | 18 | 54 | 72 |

Overall language composition is 24 Russian-only, 24 Kazakh-only, 24 English-only and 24 cross-language pairs. Cross-language directions are RU-KK (8), EN-RU (8), EN-KK (4) and RU-EN (4). The split is not language-stratified: development has EN 12, RU 8 and KK 4; all cross-language families are in test. Language-specific results will consequently have small denominators.

The split is deterministic: sort the 24 family IDs by ascending SHA256 of `orgdiff-portfolio-v1-family-split-2026-11-03` + `:` + `family_id`. The first six are development; all others are test. The exact family lists are in `cases.json`. Every textual variant of one family remains in one split. Do not move cases after observing predictions.

## Use and limits

Freeze the dataset and record its SHA256 before the first algorithm run. Do not send IDs, categories, language labels, rationales, gold labels, context questions or split metadata to the model. Any development-driven threshold or rule changes must be completed before a new test run and disclosed. A benchmark on an already inspected test set is a disclosed rerun, not a fresh holdout.

Report binary equivalence and conflict on determinate cases with their exact denominators. Report ambiguous behavior separately; never coerce null gold labels to false. Account for an abstaining/review decision separately from an incorrect binary class so abstention cannot inflate scored accuracy by silently dropping hard cases. Report family overlap checks and per-category errors. The families are deliberately correlated; 96 rows are not 96 independent real-world observations. Within determinate labels, the majority class for either task is two thirds, so accuracy alone is insufficient.

This modest synthetic set measures sensitivity to explicitly written action, object, scope, negation and cross-language distinctions. It does not establish production accuracy, extraction quality, matching performance on entire organizations, real-world error prevalence, calibrated probabilities or robust language generalization. Kazakh wording received an AI author proofreading pass only. A human/native-speaker annotation study and an independently sourced corpus remain future validation work. No new examples should be added or corrected in response to model predictions within v1.0.1; label-only corrections before the first benchmark must be logged and resealed, while post-benchmark changes require a new dataset version and a disclosed comparison.

## Pre-benchmark second review

A second agent reviewed all 96 pairs without predictions. Two English game-moderation formulations now explicitly specify text chat, removing a voice/text ambiguity. Gold labels are unchanged. This wording-only correction was resealed as version 1.0.1 before the first benchmark. This is an AI second read, not external human or native-speaker validation.
