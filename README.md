# OrgDiff AI · v0.1.0

**An experimental, local workspace for reviewing organizational change with document evidence.**

Compare organizational documents before and after a reorganization, inspect the extracted structure, and review candidate changes against exact source quotations. OrgDiff supports an analyst's judgment; it does not automate employment decisions. Documents and Qwen inference stay on the local machine.

[Architecture](docs/ARCHITECTURE.md) · [Measured evaluation](docs/EVALUATION.md) · [Release verification](docs/VERIFICATION.md) · [Code review](docs/CODE_REVIEW_V0.1.0.md)

## Product and evidence

- Upload text-layer PDF, DOCX, XLSX, CSV or structured JSON on either side.
- Inspect and correct departments, roles, responsibilities, reporting links and source references.
- Explore an organizational diagram and compare before/after structures.
- Run normalized exact, TF-IDF or locally adjudicated hybrid matching.
- Review candidate transfers, overlaps, new/missing duties, role continuity, structural changes, conflicts and insufficient evidence.
- Confirm, reject or mark findings for review; download JSON/CSV and original source files.
- Persist jobs, progress and failures in SQLite with heartbeat, lease recovery and fenced output commits.

These are real browser captures from uploaded synthetic documents and the running API:

![Actual insufficient-evidence finding and source quotations](frontend/evidence/uncertainty-detail-desktop.png)

![Actual comparison workspace](frontend/evidence/comparison-desktop.png)

More captures and tested mobile states: [frontend evidence](frontend/VERIFICATION.md). Model-free CI runs do not overwrite the curated screenshots.

## Architecture

```mermaid
flowchart LR
  UI[React / TypeScript] --> API[FastAPI / Pydantic]
  API --> DB[(SQLite / SQLAlchemy)]
  DB --> Jobs[Leased local worker]
  Jobs --> Ingest[Bounded document readers]
  Ingest --> Blocks[Immutable source blocks]
  Blocks --> Extract[Structured import or Qwen extraction]
  Extract --> Match[Exact / TF-IDF candidates]
  Match --> Qwen[Existing local Qwen3]
  Qwen --> Verify[Schema / graph / quote checks]
  Verify --> Findings[Human-reviewed findings]
  Findings --> DB
```

Python 3.12+, FastAPI, Pydantic, SQLAlchemy/Alembic, PyMuPDF, python-docx, openpyxl, NumPy, SciPy and scikit-learn provide the backend. React, Vite, Tailwind, Radix-based components, TanStack Query, Lucide and React Flow provide the Russian-language UI. Fonts are bundled locally. PostgreSQL is configurable but is not part of the verified deployment.

The worker is a durable single-machine queue, not a distributed broker. Default deployment is one API process on loopback. See [pipeline details](docs/AI_PIPELINE.md) and [security boundaries](docs/SECURITY.md).

## Windows installation

The verified environment uses Python 3.12.14 and Node 24.22.1. Supply Python 3.12+ and pnpm/Node, or reuse the existing Codex runtime when present. The pinned NumPy/SciPy release requires Python 3.12 or later; older Python 3.11 is not supported by this lockfile. Docker is unnecessary.

```powershell
git clone https://github.com/kairagz27/OrgDiff-AI.git
cd OrgDiff-AI
.\scripts\bootstrap.ps1
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\scripts\frontend.ps1 build
```

Configure the existing GGUF/runtime paths in ignored `.env`, then start:

```powershell
.\scripts\start-model.ps1
.\scripts\start.ps1
```

Open [localhost:8000](http://127.0.0.1:8000). The first command reuses existing model files and starts a hidden local helper; it generates a project-local bearer key when absent. It does not download a model or modify global Windows settings. The second command migrates SQLite and serves the built UI/API.

Ollama, llama.cpp and LM Studio are interchangeable through `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_CONTEXT_SIZE`, `LLM_TIMEOUT` and `LLM_MAX_OUTPUT_TOKENS`. Defaults reuse **Qwen3-8B Q4_K_M**, 4096-token context, one inference slot and non-thinking structured JSON. Only loopback HTTP inference URLs are accepted. No paid cloud LLM or extra embedding model is required. See [model setup](docs/LOCAL_MODEL_SETUP.md).

## Demonstration

Choose the fictional **Север** demo or upload `demo/sever_before.json` and `demo/sever_after.json`. Extract both structures, review their evidence and run TF-IDF or hybrid analysis. The demo imports actual source files; it never seeds findings or model answers. CSV/XLSX/JSON imports are explicitly deterministic; `demo/qwen_smoke.docx` exercises real Qwen extraction.

Keep coverage partial until the supplied documents have been checked. Unchecked candidates, missing context and an exhausted inference budget do not prove a function was removed. Shared responsibility is not automatically a violation. A cosine score or Qwen boolean is not a calibrated confidence probability.

## Evaluation: independent challenge and disclosed repair

The release dataset contains **96 AI-assisted synthetic pairs**, authored by a separate agent without consulting the implementation, original demo or prior outputs. A labels-only second read preceded all predictions. A fixed family split assigns 24 development and 72 test cases; the test side contains **54 determinate and 18 ambiguous cases**. Gold labels and rationales never enter inference prompts. Ambiguous labels are null, not artificial negatives.

The first independent run exposed a real output-contract defect: Qwen omitted optional conflict/review flags and Pydantic defaulted them to false. An unrelated tower-lamp diagnostic confirmed the omission. All decision flags are now required and malformed answers fail validation. The first result is preserved; the corrected repeat uses an already inspected test set and is **not a new blind holdout**. Thresholds, lexical weights, model, prompts and gold labels were not tuned against its errors.

| Method / test split | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Normalized exact | 0.000 | 0.000 | 0.000 |
| Production transductive TF-IDF | 0.000 | 0.000 | 0.000 |
| TF-IDF fitted only on development | 0.160 | 0.222 | 0.186 |
| Qwen given-pair, contract-repair repeat | 0.562 | 1.000 | 0.720 |

Test decision coverage for Qwen was **54/54**. Its equivalence confusion counts were **18 TP, 14 FP, 0 FN, 22 TN**. Conflict F1 changed from **0.000** in the initial run to **0.765** after requiring explicit output flags (13 TP, 3 FP, 5 FN, 33 TN). Ambiguous review remained **0/18**; all 18 received forced binary decisions. The constructed production retrieval probe selected its positive target in **13/18** cases. These failures are retained, not tuned away.

Read the full [evaluation report](docs/EVALUATION.md), [dataset card](evaluation/portfolio_v1/DATASET_CARD.md), [leakage audit](docs/DATA_LEAKAGE_AUDIT.md), [original independent run](evaluation/results/portfolio-v1-initial.md) and [corrected repeat](evaluation/results/portfolio-v1.md). The older 14-pair results are development regressions, not the release's accuracy claim. Given-pair adjudication, production singleton matching and constructed retrieval probes are reported separately; none establishes full-document production accuracy.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.portfolio --hybrid --evaluation-phase post_contract_repair_repeat --output .local/repeated-evaluation.json
```

Re-running the published cases is reproducible regression evidence, not an unseen test. Labels have no external human/native-speaker validation; unknown model pretraining overlap cannot be excluded.

## Verification and quality gates

The final Windows run passed **152 Python tests**, **33 frontend unit tests**, TypeScript/Vite build and **3 full browser tests**. The same three browser tests also passed in a separate real API environment without a model. Backend coverage is **88.29% combined statement/branch coverage** (91.31% statements, 79.94% branches); the 80% combined gate passed. Ruff, migrations, dependency consistency and dependency audits passed. Hosted GitHub Actions has not run for these unpublished changes.

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-branch --cov-fail-under=80
.\.venv\Scripts\python.exe -m ruff check backend evaluation scripts
.\scripts\frontend.ps1 test
.\scripts\frontend.ps1 build
$env:ORGDIFF_UI_URL = 'http://127.0.0.1:8000'
$env:ORGDIFF_CAPTURE_EVIDENCE = 'false'
.\scripts\frontend.ps1 test:e2e
.\.venv\Scripts\python.exe scripts/audit_repository.py
```

A Windows GitHub Actions workflow with pinned action SHAs checks offline tests, coverage, source history and a real TF-IDF browser flow without Qwen. Its model-free conditions were reproduced locally. Hosted Actions status is not claimed before publication. Real Qwen benchmark, adversarial extraction and HTTP smoke are separate hardware-dependent checks; test doubles are confined to automated tests.

## API

Interactive documentation: [localhost:8000/docs](http://127.0.0.1:8000/docs). Core routes cover project/document CRUD, source download, queued extraction/analysis, snapshot edits, job status, findings/review, JSON/CSV export, safe configuration and configured-model health.

## Security and limitations

Uploads have byte, archive/XML, worksheet-coordinate/cell and extracted-text limits. Filenames cannot control storage paths; failed writes/transactions clean up ordinary orphan-file cases. Local inference ignores machine proxies, does not follow redirects, and bounds response bytes. The model adapter offers no shell, file or browsing tools. Source text is untrusted; exact citations establish provenance, not policy authority or semantic entailment. Recognized model-control instructions reject unstructured extraction before inference and require manual review or verified structured input. A disclosed 11-attack regression preserved its initial failure; after hardening, eight inputs were blocked and three were processed without observed substitution, with a separate successful clean control. This does not prove immunity to unseen injections.

The application has no multi-user authentication and must stay on a trusted local computer. Native document parsers are not isolated in an OS sandbox. Filesystem and database operations are not a single atomic transaction; hard crashes, locked files and historical storage copies still need local recovery. Logical deletion is not secure erasure.

Qwen can confuse related actions, scope and modality. Bounded lexical retrieval can miss translations. OCR, PDF report export, broad merge/split inference, calibrated probabilities and distributed workers remain outside v0.1.0. Do not use this prototype for unattended organizational decisions. [Security review](docs/SECURITY_REVIEW_V0.1.0.md) records tested limits and remaining risks.

## Release and learning

Source remote: [private kairagz27/OrgDiff-AI](https://github.com/kairagz27/OrgDiff-AI). Model weights, `.env`, credentials, databases, caches and user documents are excluded from Git. Release assets contain code, synthetic fixtures and measured evidence only.

[Release notes](docs/RELEASE_NOTES_v0.1.0.md) · [Learning notes](docs/LEARNING_NOTES.md) · [Ten interview defense questions](docs/INTERVIEW_DEFENSE.md) · [Dependency considerations](docs/DEPENDENCIES.md)
