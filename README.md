# OrgDiff AI

**Local organizational intelligence with verifiable document evidence.**

OrgDiff AI helps analysts compare organizational documents before and after a reorganization. It identifies changed responsibility, overlapping authority, role continuity and gaps in the available evidence. A reviewer can inspect quotations, correct the extracted structure and confirm or reject findings.

This is a local decision-support MVP, not an automatic staffing or employment-decision system. Documents and inference remain on the machine. It reuses an installed **Qwen3-8B Q4_K_M** model; it does not require cloud LLM APIs, Docker or an automatic model download.

## Problem and solution

Reorganizations can leave unclear ownership, duplicate responsibilities or undocumented transfers. Comparing old and new policies by hand is slow and difficult to audit. OrgDiff separates parsing, extraction, matching, local model adjudication and evidence verification so each reported change can be checked against actual source text.

## Product features

- Russian-language workspace with projects, before/after uploads, extraction review, organization diagrams and side-by-side comparison.
- PDF text-layer, DOCX, XLSX, CSV and structured JSON inputs. Image-only PDFs receive an OCR-needed message.
- Validated department, role, responsibility, reporting and source-reference records.
- Normalized exact, TF-IDF/cosine and real local-Qwen hybrid matching.
- Eight finding categories, categorical uncertainty, explicit partial/complete coverage, and intentional shared-ownership handling.
- Evidence quotations with document and source location, human review statuses and JSON/CSV exports.
- Persistent local jobs with saved progress, bounded concurrency, leases, heartbeat and crash recovery.
- Synthetic uploadable fixtures and a measured, reproducible evaluation suite.

## Architecture

```mermaid
flowchart LR
  UI[React · TypeScript · Vite] --> API[FastAPI]
  API --> DB[(SQLite / SQLAlchemy)]
  DB --> Queue[Persistent local jobs]
  Queue --> Parse[Located document blocks]
  Parse --> Extract[Structured import / Qwen extraction]
  Extract --> Match[Exact / TF-IDF candidates]
  Match --> Qwen[Existing local Qwen3]
  Qwen --> Verify[Schema · graph · quote verification]
  Verify --> Findings[Reviewable findings]
  Findings --> DB
```

The backend uses Python 3.11+, FastAPI, Pydantic, SQLAlchemy, Alembic, PyMuPDF, python-docx, openpyxl, NumPy and scikit-learn. The frontend uses React, TypeScript, Vite, Tailwind, shadcn-style Radix components, Lucide, TanStack Query and React Flow. Interface fonts are bundled locally.

See [architecture](docs/ARCHITECTURE.md), [AI pipeline](docs/AI_PIPELINE.md), [environment audit](docs/ENVIRONMENT.md) and [dependency decisions](docs/DEPENDENCIES.md).

## Screenshots

Actual browser captures of the running local application:

![OrgDiff AI project dashboard](frontend/evidence/dashboard-populated-desktop.png)

![Before/after organization comparison](frontend/evidence/comparison-desktop.png)

![Finding details and verifiable evidence](frontend/evidence/finding-detail-desktop.png)

## Installation on Windows

Requirements: Python 3.11+ with pip/venv, Node.js compatible with the frontend package, pnpm, and an existing local inference server or existing Qwen GGUF plus llama.cpp. The audited development setup used Python **3.12.14**, Node **24.22.1** and pnpm **11.25.0**. No global Windows settings need changing.

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Bootstrap prefers an already bundled Python runtime when present; otherwise it uses `py`. The frontend helper uses system pnpm or an existing bundled pnpm without changing global PATH. If needed, pass existing executable paths to `-Python` and `-Pnpm`. Bootstrap pins the venv installer to pip 26.3 and installs locked dependencies. Keep model paths and any local inference bearer key in ignored `.env`; never commit them. Configure the six LLM variables plus the optional local server paths described in [local model setup](docs/LOCAL_MODEL_SETUP.md).

```powershell
# Terminal 1: only if the existing inference server is not already running
powershell -ExecutionPolicy Bypass -File scripts/start-model.ps1

# Build the actual frontend from the repository root
.\scripts\frontend.ps1 build

# Terminal 2: migrate SQLite and serve API + built UI on loopback
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open [OrgDiff AI](http://127.0.0.1:8000). The API serves the production frontend from the same origin. For frontend development, run `.\scripts\frontend.ps1 dev` from the root (or `pnpm dev` in `frontend`); Vite proxies API requests to the local backend.

SQLite is the default. For PostgreSQL, install the optional `postgres` dependencies, set `DATABASE_URL` to a local database and run Alembic. PostgreSQL load/deployment testing is not claimed by this MVP.

## Usage and demonstration

1. Open the dashboard and create a project, or choose the fictional demo project.
2. Upload `demo/sever_before.json` and `demo/sever_after.json` on their respective sides. Extract each snapshot and inspect roles, duties and evidence. The demo shortcut imports documents through the real parser; it does not insert prepared findings.
3. Keep coverage partial unless you have checked that the supplied documents are complete. Edit entities only with valid supporting source references.
4. Select a matching method and run analysis. Watch saved job progress, then open findings and their evidence.
5. Confirm, reject or mark findings for review, and export JSON or CSV.

JSON/CSV/XLSX with supported columns use deterministic structured import. To exercise the real local model, upload `demo/qwen_smoke.docx` or the full DOCX pair. Unstructured extraction requires the configured model to be available.

Regenerate fictional files with `.\.venv\Scripts\python.exe scripts/demo_generate.py`. Do not upload every representation simultaneously: they repeat the same source facts. See [demo notes](demo/README.md).

## AI / ML pipeline

Ingestion preserves real source locations. Bounded chunking manages the context window. Qwen extracts unstructured facts into validated records, while structured imports stay explicitly labeled. Normalization preserves original wording. TF-IDF ranks candidate equivalents; hybrid mode asks local Qwen about disputed matches. Deterministic checks verify graph links and exact quotations before findings are stored.

An unmatched function in partial documents produces insufficient evidence. Shared responsibility is not automatically a violation. Cosine scores are similarity measurements, not confidence percentages. Full mathematical explanations and exercises are in [learning notes](docs/LEARNING_NOTES.md).

## Evaluation metrics

Measured on **14 synthetic responsibility pairs** on 3 November 2026. This is a small regression benchmark, not production accuracy.

| Method | Precision | Recall | F1 | FP / FN |
| --- | ---: | ---: | ---: | --- |
| Normalized exact | 1.000 | 0.500 | 0.667 | 0 / 4 |
| TF-IDF + cosine | 0.833 | 0.625 | 0.714 | 1 / 3 |
| Hybrid + real local Qwen3 | 1.000 | 1.000 | 1.000 | 0 / 0 |
| Optional embeddings | Not installed | — | — | — |

The separate full snapshot comparison is a useful counterexample: TF-IDF finding F1 was **1.000**, while hybrid finding F1 was **0.941** because it added an extra insufficient-evidence alert for a second owner of an existing duty. Valid finding references were **28/28** for TF-IDF and **31/31** for hybrid. Real DOCX extraction produced one department, one role and one duty with three valid references in **2.337 s**; strict exact-span entity F1 was **0.667** due to a responsibility boundary mismatch. The earlier checkpoint and its errors are preserved in the evaluation artifacts.

Reproduce the actual local model experiment:

```powershell
.\.venv\Scripts\python.exe -m evaluation.run --hybrid --llm-extraction
```

See [evaluation methodology and errors](docs/EVALUATION.md), [measured JSON](evaluation/results/latest.json) and [generated report](evaluation/results/latest.md). Skipped or failed model runs retain null metrics; no scores are invented.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check backend evaluation scripts/demo_generate.py
.\scripts\frontend.ps1 test
.\scripts\frontend.ps1 build
.\scripts\frontend.ps1 test:e2e
```

On Windows, browser tests automatically reuse installed Google Chrome or Microsoft Edge. This machine uses `C:\Program Files\Google\Chrome\Application\chrome.exe`; no browser download is required. `ORGDIFF_CHROME_PATH` optionally overrides the executable. Set `$env:ORGDIFF_UI_URL = 'http://127.0.0.1:8000'` before the E2E command to test the running production build; otherwise the test starts Vite automatically.

Offline tests may use an explicitly identified fake inference provider. Real model validation is separate. Test status, actual browser screenshots and remaining verification gaps are recorded in [verification](docs/VERIFICATION.md).

Verified on Windows: **67 Python tests**, **11 frontend unit tests** and **3 production-server Playwright tests** passed. TypeScript/Vite build, Ruff, Alembic metadata checks and dependency audits passed. A separate [real HTTP smoke](evaluation/results/app-smoke.json) ran hybrid Qwen analysis and DOCX extraction through the actual worker/API, verified 31 source references, saved review status and exported both report formats.

## API documentation

Interactive OpenAPI documentation: [localhost /docs](http://127.0.0.1:8000/docs).

| Method / path | Purpose |
| --- | --- |
| `GET /api/health`, `GET /api/llm/health` | Application, server and configured-model checks |
| `GET /api/settings` | Nonsecret inference configuration |
| `GET/POST /api/projects` | List and create analyses |
| `POST /api/projects/demo` | Import fictional documents through the normal ingestion path |
| `GET/POST /api/projects/{id}/documents` | Inspect / upload before or after documents |
| `POST /api/projects/{id}/extract` | Queue extraction for a selected side |
| `GET /api/projects/{id}/snapshots` | Read validated before/after snapshots |
| `PUT /api/projects/{id}/snapshots/{side}` | Save evidence-checked human corrections |
| `POST /api/projects/{id}/analyze` | Queue exact, TF-IDF or hybrid comparison |
| `GET /api/jobs/{id}` | Inspect persisted progress or failure |
| `GET /api/projects/{id}/findings` | Read actual findings |
| `PATCH /api/findings/{id}` | Save human review status and note |
| `GET /api/projects/{id}/export?format=json` | Download report; CSV is also supported |
| `DELETE /api/projects/{id}` | Delete local project data |

## Security and privacy

Loopback-only inference, bounded uploads, filename/archive validation, no macro execution, untrusted document prompts, Pydantic output validation and exact citation checks reduce risk. Real documents, logs, databases, `.env` and GGUF weights are ignored by Git. No hidden telemetry or cloud model is required. CSV exports neutralize spreadsheet formula prefixes.

This app has no multi-user authentication and must stay on a trusted local machine. Provenance checks do not prove semantic correctness. See the precise [security boundaries](docs/SECURITY.md).

## Limitations and next steps

Small synthetic datasets, variable LLM judgments, strict extraction span boundaries, lexical multilingual retrieval limits and long-document context boundaries remain visible limitations. OCR, calibrated confidence, optional multilingual embeddings, broad merge/split inference, PDF report export, multi-user auth and distributed workers are future work. SQLite jobs are durable local processing, not a distributed queue.

The supplied [GitHub repository](https://github.com/kairagz27/OrgDiff-AI) was already private and empty at the start. Local development does not imply that changes have been published; the first push requires the user's explicit approval.
