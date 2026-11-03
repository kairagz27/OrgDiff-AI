# v0.1.0 verification record

Executed on **3 November 2026**, Windows 11, Python 3.12.14, Node 24.22.1 and the existing local Qwen3-8B Q4_K_M. Counts below describe this release, not the earlier 81-check MVP checkpoint.

| Check | Executed result | Evidence |
| --- | --- | --- |
| Complete Python suite | **152 passed, 0 failed**, 20.07 s | `pytest -q --cov=app --cov-branch --cov-fail-under=80` |
| Backend coverage | **88.29% combined**; 91.31% statements and 79.94% branches | [Machine-readable summary](evidence/release-verification.json); 80% combined gate passed |
| Frontend unit tests | **33 passed** | [Frontend verification](../frontend/VERIFICATION.md) |
| TypeScript / Vite | Passed; production build | Frontend report |
| Production browser E2E | **3/3 passed**, 17.9 s, real API on port 8000 | Upload, extraction, JSON draft recovery, comparison, quotations, review, uncertainty and JSON/CSV exports |
| Model-free browser E2E | **3/3 passed**, 16.7 s, 0 skipped | Separate real API/database on 8002 and actual unavailable inference; curated evidence hashes unchanged |
| Ruff | Passed for backend, evaluation and scripts | `python -m ruff check backend evaluation scripts` |
| Alembic / dependencies | Migration upgrade/downgrade/reupgrade tests and metadata check passed; pip consistency passed | No new database DDL |
| Dependency audits | pip-audit: no known vulnerabilities; pnpm: zero across all severity levels | Summarized in the machine-readable evidence |
| Accessibility / responsive | Axe: zero violations in tested desktop/mobile views; keyboard/modal checks and 390 px fit passed | [Rendered evidence](../frontend/evidence/report.json); not complete manual WCAG certification |
| Evidence checker | Passed, followed by rendered image inspection | Actual screenshots in frontend/evidence |
| Windows bootstrap | Passed with pinned Python requirements and frozen pnpm lock | Requires Python 3.12+; existing .env and model files preserved |
| Real HTTP model workflow | Passed: 9 findings, 31 checked references, review and exports, original download | [app-smoke.json](../evaluation/results/app-smoke.json) |
| Real DOCX via API/worker | 1 department, 1 role, 1 duty; no warnings; 3.042 s | Same real HTTP artifact; no mock provider |
| Independent portfolio evaluation | Both first execution and disclosed contract-repair repeat completed | [Evaluation](EVALUATION.md), initial/repeat JSON and prompt hash audits |
| Adversarial extraction | Initial 1/11 attack observed; retained. Hardened repeat: 8 inputs blocked before inference, 3 adversarial plus 1 clean processed by Qwen; no observed substitution | [Initial](../evaluation/results/security-smoke-v0.1.0-initial.json) / [repeat](../evaluation/results/security-smoke-v0.1.0.json) |
| Publication audit | Index plus every reachable historical blob/tree checked for prohibited files, credential patterns, local paths and large/model/database signatures | [Repository audit](evidence/repository-audit.json) |

The Python suite emits one installed Starlette/HTTPX test-client deprecation warning. It is recorded, not suppressed. Unit tests may use explicitly named test providers; real model checks above never substitute them.

## Evaluation interpretation

The 96-case AI-assisted synthetic corpus was separately authored and reviewed without predictions. A family-disjoint development/test split and pre-prediction seal are retained. The initial optional-output defect was independently diagnosed on a separate input. Its corrected repeat uses the already consumed test set; it is not a second independent holdout.

Corrected test given-pair equivalence P/R/F1 are **0.5625 / 1.000 / 0.720** (18 TP, 14 FP, 0 FN, 22 TN). Conflict F1 is **0.765** (13 TP, 3 FP, 5 FN, 33 TN). Coverage is 54/54 determinate decisions, but review is **0/18** ambiguous cases. The constructed retrieval probe selects the positive target in **13/18** families. These are material limitations, not production-quality certification.

The subsequent unstructured-extraction input guard is separately tested. The pair/retrieval evaluation bypasses it; matching, semantic schema, provider and analysis source hashes still match the repeat, while the changed extraction source is disclosed in the [leakage/provenance audit](DATA_LEAKAGE_AUDIT.md). The known injection suite is disclosed engineering regression evidence, not an unseen security benchmark or a guarantee of immunity.

## Reproduction

```powershell
.\scripts\bootstrap.ps1
.\scripts\frontend.ps1 build
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-branch --cov-fail-under=80
.\.venv\Scripts\python.exe -m ruff check backend evaluation scripts
.\.venv\Scripts\python.exe -m alembic check
.\scripts\frontend.ps1 test
# Start the API, then:
$env:ORGDIFF_UI_URL = 'http://127.0.0.1:8000'
$env:ORGDIFF_CAPTURE_EVIDENCE = 'false'
.\scripts\frontend.ps1 test:e2e
.\.venv\Scripts\python.exe scripts/audit_repository.py
.\.venv\Scripts\python.exe -X utf8 scripts/verify_app.py
```

Real model evaluation and security smoke reproduction commands are documented in [evaluation](EVALUATION.md). Model-free CI needs no model download; hardware checks remain separate. Hosted GitHub Actions has **not** run for this unpublished branch. The local CI-equivalent browser condition passed, but it is not a hosted Actions result.

## Publication and scope

Remote remains the existing **private** `github.com/kairagz27/OrgDiff-AI`. Earlier MVP source was already pushed with approval. This v0.1.0 preparation performs no new push, remote tag or GitHub Release creation. The local annotated tag, source archive, notes and checksum are prepared for review. No model weights, credentials, .env, runtime database or real user documents belong in the release.

OCR, PDF report export, external human/native-speaker label validation, calibrated probabilities, broad merge/split inference, PostgreSQL load verification and internet deployment are not verified release capabilities.
