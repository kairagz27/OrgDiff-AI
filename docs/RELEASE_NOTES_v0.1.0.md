# OrgDiff AI v0.1.0

Prepared 3 November 2026 as an experimental local portfolio release. The existing
remote is private. The release tag/archive are local; no new push or hosted GitHub
Release is performed by this preparation.

## Quality and safety changes

- Preserve model uncertainty, candidate-shortlist limits and exhausted request
  budgets instead of manufacturing absent functions.
- Require explicit semantic flags; reject incomplete/inconsistent model answers.
  Semantic matches remain tentative rather than presenting a binary decision as
  calibrated confidence.
- Retain heading evidence across long Word chunks, validate deep reporting graphs
  iteratively and expose ambiguous duplicate department labels.
- Bound Office/XML/cell expansion, extracted text and local inference responses;
  clean ordinary upload failures; reject malformed documents as client errors.
- Reject recognized model-control instructions before unstructured extraction.
  Fresh local model startup generates/reuses a project-local bearer key.
- Recover malformed JSON drafts, invalidate stale findings, verify displayed quote
  metadata, preserve failed-job retry parameters and support successful empty reports.
- Add pinned Windows CI gates, a historical/index publication audit and exact-byte
  preservation for sealed evaluation material.

No new major product feature or database schema migration is introduced. The locked
NumPy/SciPy versions require Python **3.12+**; the launcher now checks that minimum.

## Evaluation

A separate author created 96 synthetic cases, followed by a labels-only second read
and pre-prediction seal. Development/test is grouped by family (24/72 cases); the
test side has 54 determinate and 18 ambiguous examples. Gold never enters prompts.
These are AI-assisted labels, without independent human/native-speaker validation.

| Test experiment | Equivalence F1 | Conflict F1 | Ambiguous review | Retrieval target |
| --- | ---: | ---: | ---: | ---: |
| First independent run | 0.720 | 0.000 | 0/18 | 13/18 |
| Disclosed required-field repair repeat | 0.720 | 0.765 | 0/18 | 13/18 |

The repeat is **not a new blind holdout**. No threshold, weights, prompt or label
was tuned against the test errors. Equivalence still has 14 false positives among
36 determinate negatives, and ambiguity handling remains poor. Given-pair quality
does not establish full extraction or organizational-diff quality. All errors,
denominators, timestamps, hashes and actual timings are retained in the reports.

## Executed release checks

- 152 Python tests passed; 88.29% combined coverage, 91.31% statement coverage,
  79.94% branch coverage. The 80% combined gate passed.
- 33 frontend tests, TypeScript/Vite build and 3 production E2E tests passed.
  The same 3 E2E flows passed against a separate real API with inference unavailable.
- Ruff, migration checks, dependency consistency, pip-audit and pnpm audit passed.
- Real HTTP hybrid/DOCX flow passed: 9 findings, 31 verified references and exports.
- Real adversarial extraction initially followed one of 11 attacks. The retained
  hardening repeat blocked eight before inference; the remaining three attacks and
  a clean control retained the legitimate policy. This is not universal immunity.
- Screenshots are actual browser captures; model-free CI preserves curated evidence.

Hosted GitHub Actions execution is pending publication. Local parity is not a claim
of hosted CI success. One installed Starlette/HTTPX TestClient deprecation warning
is recorded in verification.

## Known limits and next evidence

Keep the service on a trusted local machine. It has no multi-user authentication or
native-parser process sandbox. Exact quotations prove provenance, not policy
authority or semantic entailment. Recognized-control rejection can require manual
structured input for legitimate documents describing model instructions. Bounded
retrieval can miss translations; model judgments and abstention require review.

The next quality study should use a new human/native-speaker-reviewed corpus and
separate retrieval, extraction, finding and abstention metrics. OCR, embeddings,
PDF export, broad merge/split reasoning and distributed workers remain future work.

## Artifacts and rollback

The local annotated `v0.1.0` tag identifies the reviewed source. Its ZIP archive and
SHA256 checksum are prepared under ignored `.local/releases/`. Weights, credentials,
real documents, runtime databases and caches are excluded. Keep local `.env` and
private data separately when switching versions. The pre-release base is `4ecd044`;
there is no database migration to reverse for this code-only release.

See [verification](VERIFICATION.md), [code review](CODE_REVIEW_V0.1.0.md),
[evaluation](EVALUATION.md), [leakage/provenance](DATA_LEAKAGE_AUDIT.md),
[security review](SECURITY_REVIEW_V0.1.0.md), and
[ten interview defense questions](INTERVIEW_DEFENSE.md).
