# OrgDiff AI

**See what changed in a reorganization, and trace each finding back to the source.**

OrgDiff AI gives HR operations and transformation teams a local workspace for
reviewing role descriptions, reporting lines and responsibilities. Compare two
versions of the organization, see where ownership may have moved or overlapped,
and decide which findings to confirm before sharing a report.

React · TypeScript · Python · FastAPI · SQLAlchemy · SQLite · TF-IDF · Qwen3 via llama.cpp (optional)

[Run the demo](#run-the-demo) · [See the product](#see-the-product) ·
[My contribution](#my-contribution) · [Architecture](#how-it-works) · [Measured results](#what-we-measured) · [Русский](README.ru.md)

![The OrgDiff workspace showing a finding, its original quotation and the human review controls](frontend/evidence/uncertainty-detail-desktop.png)

## My contribution

I'm **[Agzam Kairbek](https://github.com/kairagz27)**, the developer and maintainer of OrgDiff AI. My focus was giving reviewers a way to check a model-assisted finding before it became part of a report.

- **Document structure and provenance.** Built the import and extraction flow around source blocks with document locations. The reviewer can inspect and edit the extracted roles and reporting lines before running a comparison. [Ingestion](backend/app/ingestion.py) · [Extraction](backend/app/extraction.py)
- **Comparison with a local baseline.** Built candidate retrieval with exact matching and TF-IDF, plus an optional local Qwen3 step. Findings retain their source references; when the documents don't cover a responsibility, the result calls for review instead of declaring it removed. [Matching](backend/app/matching.py) · [Analysis](backend/app/analysis.py)
- **Review, export and evaluation.** Built the workspace for reading quotations next to findings, recording review decisions and exporting them. Documented a reproducible synthetic evaluation and reported the missed ambiguities alongside the scores. [Findings panel](frontend/src/pages/components/FindingsPanel.tsx) · [Review workflow](frontend/VERIFICATION.md) · [Evaluation](docs/EVALUATION.md)

## See the product

Reorganizations rarely come with a clean change log. A role might get a new
title while keeping the same work, two teams might be assigned the same approval,
or an apparent removal might simply be missing from the documents. A text diff
shows edits. OrgDiff brings together the roles, their duties and the source
passages an analyst needs to check what changed.

1. **Compare two versions.** Import DOCX, text-layer PDF, XLSX, CSV or JSON and check the extracted departments, roles, responsibilities and reporting lines.
2. **Investigate changes.** Open candidate transfers, overlaps or conflicts next to the original quotations. Missing evidence is surfaced for review.
3. **Share reviewed findings.** Confirm, reject or flag findings, then export the report with its sources and review statuses as JSON or CSV.

The live Russian-language UI is shown with fictional documents.
[Side-by-side comparison screenshot](frontend/evidence/comparison-desktop.png) ·
[More screenshots and browser checks](frontend/VERIFICATION.md).

## Run the demo

The verified setup is Windows with Git, Python 3.12, Node.js 24 and pnpm 11.25.0.
The first install downloads the application dependencies. The structured demo
runs without an AI model, GPU or cloud account.

```powershell
git clone https://github.com/kairagz27/OrgDiff-AI.git
cd OrgDiff-AI
.\scripts\bootstrap.ps1
.\scripts\frontend.ps1 build
.\scripts\start.ps1
```

1. Open [OrgDiff on localhost](http://127.0.0.1:8000) and click **Открыть демо** (Open demo).
2. Click **Извлечь структуру** (Extract structure) on both sides, one at a time.
3. Select **TF-IDF baseline**, then click **Анализировать** (Analyze).
4. Open **Выводы** (Findings) and check a quotation before saving a review decision.

The demo imports two fictional reorganization documents and runs the real analysis
pipeline. It leaves document coverage partial so the archive responsibility is
flagged for investigation. [Demo fixtures](demo/README.md).

For unstructured PDF/DOCX extraction or hybrid matching, configure an existing
local model with `.env.example` and follow the
[local model setup](docs/LOCAL_MODEL_SETUP.md). Qwen3-8B Q4_K_M was tested with
llama.cpp. Structured JSON, CSV and XLSX use deterministic imports.

## How it works

```mermaid
flowchart LR
  Docs["Before and after documents"] --> Blocks["Source blocks"]
  Blocks --> Snapshots["Editable organization snapshots"]
  Model["Optional local Qwen3"] -.->|Extract from prose| Snapshots
  Snapshots --> Match["Exact / TF-IDF candidates"]
  Model -.->|Judge candidates| Match
  Match --> Review["Findings with source quotes"]
  Review --> Export["Reviewed JSON / CSV"]
```

React and TypeScript provide the workspace. FastAPI and a local SQLite database
serve documents and persist queued jobs, snapshots and findings. A leased worker
executes extraction and comparison. Analysis uses a fixed snapshot revision so later edits can invalidate stale results. The inference adapter accepts
loopback HTTP only. [Architecture](docs/ARCHITECTURE.md) · [AI pipeline](docs/AI_PIPELINE.md) ·
[Local OpenAPI docs](http://127.0.0.1:8000/docs).

## What we measured

The [v0.1.1 verification report](docs/RELEASE_NOTES_v0.1.1.md#verification) records 181 Python tests, 37 frontend tests and four browser scenarios covering the demo with inference unavailable. That verifies the workflow, not model accuracy.

The recorded v0.1.0 evaluation uses 96 AI-assisted synthetic pairs in Russian,
Kazakh, English and mixed-language settings. It holds out whole case families.
The test split contains 54 labeled positive or negative pairs and 18 ambiguous
pairs scored separately. The labels have had a second review by an AI agent.

| Qwen3-8B experiment | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Equivalence of a supplied pair | 0.563 | 1.000 | 0.720 |
| Explicit conflict in a supplied pair | 0.813 | 0.722 | 0.765 |

The table comes from a repeat on the same test set after requiring explicit
decision flags. The first run and the repair are documented. Qwen gave 14 false
equivalence positives, flagged **0/18** ambiguous pairs for review, and selected
the intended match in **13/18** constructed retrieval probes. Pair judgments
measure one stage of the pipeline. Full document comparison accuracy remains
unmeasured. These historical scores predate the v0.1.1 matching fix.

[Evaluation and reproduction](docs/EVALUATION.md) ·
[Original run](evaluation/results/portfolio-v1-initial.md) ·
[Repeat](evaluation/results/portfolio-v1.md) ·
[Dataset card](evaluation/portfolio_v1/DATASET_CARD.md) ·
[Leakage audit](docs/DATA_LEAKAGE_AUDIT.md).

## Current limits

This is an early prototype for a trusted computer. Run it on loopback and keep
reviewers involved. The API has no multi-user authentication. Image-only PDFs
require OCR before import, lexical retrieval may miss translations, and a valid
quotation can still support a wrong interpretation. Review outputs before using
them in reorganization decisions. [Security model](docs/SECURITY.md).

The next evaluation milestone is a new human-reviewed multilingual set that
tests extraction, retrieval, matching and abstention separately.

## Project links

[Release notes](docs/RELEASE_NOTES_v0.1.1.md) · [Changelog](CHANGELOG.md) ·
[Report a security issue](SECURITY.md) · [Open an issue](https://github.com/kairagz27/OrgDiff-AI/issues)

Copyright © 2026 OrgDiff AI contributors. Original project files are licensed
under the [GNU Affero General Public License v3.0](LICENSE). Dependencies and
separately installed model weights carry their own terms.
[Dependency details](docs/DEPENDENCIES.md).
