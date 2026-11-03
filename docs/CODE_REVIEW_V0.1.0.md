# Architecture and code review for v0.1.0

Scope: API, persistence, durable worker, ingestion, extraction, matching, finding
generation, evaluation, frontend review/export flows and release tooling. This is
a review of the documented single-machine local MVP, not an internet deployment.

## Fixed findings

| Priority | Defect and impact | Correction and regression evidence |
| --- | --- | --- |
| P1 | Hybrid request-budget exhaustion set scores to zero and could manufacture removed/added candidates from unperformed checks. | `CandidateMatch.needs_review` propagates budget, shortlist and semantic uncertainty; complete coverage cannot override unperformed inference. `test_release_ml.py` exercises exhausted budgets and unknown scope. |
| P1 | Optional model-output flags were omitted by Qwen and silently replaced with false, hiding conflicts and uncertainty. | All four semantic fields are required. An unrelated live diagnostic and omitted-field transport regression confirm rejection of incomplete output. Both the initial benchmark and disclosed post-contract repeat are retained. |
| P1 | Real adversarial extraction followed one Russian instruction embedded in source text despite valid quotations. | Recognized model-control text now stops unstructured extraction before inference. The initial failure is retained; the repeated disclosed suite blocks eight attacks and measures the remaining four model calls separately, including its clean control. This is not universal injection immunity. |
| P1 | Spreadsheet dimensions and parser text were bounded after potentially expensive materialization. | Incremental ingestion and preflight XML, physical cell and coordinate limits; adversarial security regressions in `test_security_release.py`. |
| P2 | A Qwen binary semantic decision became score 1 and then `supported` confidence. | Only exact normalized responsibility continuity qualifies for supported transfer evidence; semantic decisions remain tentative. No calibrated probability is claimed. |
| P2 | Later chunks of a headed Word role could lose the department/position text and drop valid duties. | Validate trusted reader heading context against the immutable original block while requiring duty and quote in the actual chunk; a multi-chunk regression proves retained context. |
| P2 | Recursive reporting validation failed on a valid deep hierarchy; name-keyed department maps could collapse distinct units. | Iterative graph validation, bounded entity lists, nonblank identifiers and explicit insufficient-evidence findings for duplicate department labels. |
| P2 | Greedy finding-to-label matching was order dependent; binary metrics accepted non-boolean labels; even-sample p50 used the lower observation. | Maximum-cardinality matching, explicit boolean labels and true median. Counts/P/R/F1 are cross-checked against scikit-learn, including ambiguous-label rejection. |
| P2 | Failed file persistence could leave an orphan file before the caller's cleanup boundary. | Storage cleanup is inside the helper and caller transaction boundaries; targeted failure regressions. |
| P2 | The local inference HTTP response was eagerly buffered without a byte limit. | Streaming response limit and identity encoding, while retaining loopback-only URLs, no redirects and disabled machine proxies. |
| P2 | The JSON editor could crash on `{}`; changed documents could leave stale finding cards; a matching block ID alone could display a verified badge. | Shape-checked editor recovery, query invalidation and exact quote/metadata checks in the UI. Frontend regression suite covers these states. |

The security review details and tested parser limits are in
[SECURITY_REVIEW_V0.1.0.md](SECURITY_REVIEW_V0.1.0.md). UI details are in
[frontend review](../frontend/REVIEW_V0.1.0.md).

## Change impact and compatibility

- No database DDL change, migration or new major product feature is introduced.
- Existing project/document/snapshot/finding endpoints are retained. Internal
  semantic records gain an uncertainty flag; invalid or inconsistent model
  booleans fail validation instead of being coerced.
- Oversized snapshots/documents are intentionally rejected earlier. Existing local
  documents remain excluded from Git and are not used as benchmark labels.
- The new evaluation corpus was authored and resealed before predictions. Its test
  results must not be used to select thresholds or alter the production matcher
  within this release.
- A Windows CI workflow with immutable action references is prepared. Its hosted
  execution cannot be claimed before the branch is pushed and GitHub runs it.

## Remaining limits

The service has no multi-user authentication and must remain on a trusted local
machine. Exact source checks establish provenance, not semantic entailment. A
bounded lexical candidate list can miss translations, and uncertain model outputs
still need human review. Synthetic labels, including the second agent review, are
not external human/native-speaker validation. Unknown pretraining overlap cannot
be excluded. Broad merge/split inference, OCR and calibrated confidence remain
outside v0.1.0.

## Verification and rollback

The final executed commands and results belong to [VERIFICATION.md](VERIFICATION.md)
and the measured evaluation artifacts. Release rollback is a code rollback to the
pre-release commit `4ecd044`, after stopping the local API and preserving `.local`
and `.env` separately. There is no schema migration to reverse. Do not discard
private runtime files or reset user edits as part of a rollback.
