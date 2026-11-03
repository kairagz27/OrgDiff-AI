# Verification record

This record distinguishes actual checks from planned coverage. Date: **3 November 2026**, Windows 11.

## Executed checks

The Windows bootstrap script was also executed successfully against the pinned Python requirements and frozen pnpm lockfile. The existing local environment and model files were preserved.

| Check | Actual result | Evidence |
| --- | --- | --- |
| Hardware/runtime audit | Completed before implementation | [Environment audit](ENVIRONMENT.md) |
| Existing local Qwen discovery and startup | Existing GGUF reused; local configured-model health available | [Model setup](LOCAL_MODEL_SETUP.md) |
| Synthetic artifact generation | 9 real JSON/CSV/XLSX/DOCX fixtures generated successfully | `scripts/demo_generate.py`, `demo/` |
| Complete offline Python suite | **67 passed in 3.78 s** | Backend API, migration, pipeline and evaluation tests run together with `python -m pytest` |
| Evaluation tests | 9 passed within the aggregate suite | 3 metric tests + 6 real JSON/CSV/XLSX fixture integration cases |
| Ruff | Passed for backend, evaluation and scripts | `python -m ruff check backend evaluation scripts` |
| Alembic | Migration test passed; metadata check found no new operations | Migration test plus `alembic check` |
| Python dependency audit | No known vulnerabilities reported after project-venv pip update to 26.3 | Ignored `.local/pip-audit.json` |
| Frontend unit suite | **11 passed** | `scripts/frontend.ps1 test` |
| Frontend production build | TypeScript and code-split Vite build passed | `scripts/frontend.ps1 build` |
| Real browser flow | **3/3 Playwright tests passed** against the built app on port 8000 in 12.1 s; the development-server run also passed | Upload two JSONs, extraction, comparison, evidence, review and both exports |
| Accessibility / responsive checks | No tested WCAG AA axe violations; no overflow at 390 px; keyboard checks passed | `frontend/evidence/report.json` and actual screenshot artifacts |
| UI evidence checker | Passed | Frontend rendered evidence report |
| Frontend dependency audit | No vulnerabilities reported | Frontend final audit |
| Real Qwen extraction smoke | One department, one role and one duty; exact references; no warnings | Actual `.local/pipeline-smoke.json` (ignored), measured benchmark |
| Public real Qwen smoke | 1 department, 1 role, 1 duty, 3 verified references in 2.321 s | [qwen-smoke.json](evidence/qwen-smoke.json) |
| Complete DOCX pair extraction | 5 departments / 6 roles per side; 8 before and 9 after duty records; 19/20 valid references | [docx-extraction.json](evidence/docx-extraction.json); one before warning retained |
| Full real evaluation | Exact, TF-IDF and Qwen hybrid executed; errors preserved | [latest.json](../evaluation/results/latest.json), [methodology](EVALUATION.md) |
| Real inference timing | 27 actual calls, mean 1.639 s, maximum 2.727 s | Generated final evaluation result |
| Coverage behavior | Complete variants found removal/addition candidates; partial variants did not assert archive disappearance | Generated evaluation result |
| Real HTTP hybrid workflow | Passed with the actual local model; 9 findings, 31 verified references, review saved, JSON/CSV and original download verified | [app-smoke.json](../evaluation/results/app-smoke.json) |
| Real HTTP DOCX extraction | Actual worker/API extraction returned 1 department, 1 role, 1 duty and no warnings | [app-smoke.json](../evaluation/results/app-smoke.json) |

## Browser evidence

The executed browser flow created a project, uploaded both fictional JSON snapshots, extracted both structures, ran TF-IDF comparison, opened actual evidence, confirmed a finding and downloaded JSON and CSV. The mobile scenario used a 390 px viewport and keyboard navigation. Actual captures are in [frontend/evidence](../frontend/evidence/), including dashboard, documents, structure, comparison, findings and finding details. Screenshots are from the real app, not generated mockups.

The same-origin production-server rerun passed all three browser tests. The baseline browser test does not pretend to be a Qwen extraction test. The separate real hybrid/DOCX HTTP smoke uses no mock provider and verifies persisted jobs through the actual running API. It explicitly marks both snapshots complete to cover added/removed candidates; partial-coverage uncertainty is covered separately. Reproduce it with `.\.venv\Scripts\python.exe -X utf8 scripts/verify_app.py`; add `--keep` to retain its fictional projects for inspection. See [frontend verification](../frontend/VERIFICATION.md) for exact commands, viewports and the boundary between live API tests and intentionally controlled UI state fixtures.

The measured model result is not perfect: final hybrid full-diff finding F1 was 0.941 and strict exact-span extraction F1 was 0.667. The earlier 0.875 finding-F1 checkpoint is also retained. See [evaluation](EVALUATION.md) for the exact errors and their interpretation. Scanned-PDF OCR, embeddings, PDF report export, production deployment, broad real-company validation and PostgreSQL load testing are outside the verified MVP scope.

## Publication

The user approved the initial push on 3 November 2026 to the existing private repository `kairagz27/OrgDiff-AI`, branch `main`. Model weights, local keys, `.env`, real documents, SQLite files and caches are excluded from version control. GitHub publication concerns source code and synthetic evidence only; the application and inference continue to run locally.
