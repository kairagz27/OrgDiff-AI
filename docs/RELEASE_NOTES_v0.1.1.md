# OrgDiff AI v0.1.1

This release prepares the local organizational change workspace for open source.
The README explains who it is for, shows the working product, and walks a new
user through a synthetic demo that runs without an inference server. Original
project files are distributed under [AGPL-3.0-only](../LICENSE).

## Fixes

- Hybrid matching checks normalized text equality before skipping semantic
  adjudication. A near-perfect TF-IDF score can come from different text, such
  as instructions with reordered steps. Empty normalized text cannot be a match.
- The API advertises and enforces the lower of the configured upload limit and
  the parser's 20 MiB cap. Existing settings still load.
- The llama.cpp launcher uses the configured alias, context and loopback port.
  It reads UTF-8 paths, quotes native arguments and keeps existing bearer keys.
- The workspace distinguishes loading, failed requests and confirmed empty
  results. The demo is covered from opening the seeded documents to export.
- Repeated smoke checks save their output under ignored `.local` by default, so
  they preserve evidence from previous releases.

Existing projects, API routes and database tables require no migration for this
update. [Changelog](../CHANGELOG.md).

## Verification

- A fresh Windows checkout installed the locked dependencies and built the
  frontend without a local `.env`. The installed Python metadata reports
  version 0.1.1 and the AGPL-3.0-only license.
- 181 Python tests passed with 88.49% combined statement and branch coverage.
  Ruff, dependency checks and the 80% coverage gate passed.
- 37 frontend unit tests, TypeScript/Vite build and four Playwright scenarios
  passed with a real API and inference unavailable. These include the guided
  demo, verified citations, review, export and a mobile view.
- The real local Qwen HTTP smoke test produced nine findings and 31 checked
  references on synthetic inputs. It also verified review, structured exports,
  original download and real DOCX extraction. It completed in 18.673 seconds.
- Exact and TF-IDF methods were rerun on the sealed v0.1.0 cases. Their test
  aggregates matched the archived reports. The Qwen benchmark remains the
  historical v0.1.0 run. The new inference smoke is a functional check.

An initial Windows test run overlapped with Qwen and hit the host's
memory/virtual-memory limit. The full backend suite passed after the smoke
processes were stopped. The existing Starlette TestClient deprecation warning is
still present.

[Reproduce the evaluation](EVALUATION.md) ·
[v0.1.0 verification evidence](VERIFICATION.md) ·
[Security policy](../SECURITY.md).

## Known limits

Run on a trusted local machine. Model judgments still require manual review,
especially for cross-language matches, unclear responsibilities and incomplete
inputs. A new human-reviewed corpus is the next step toward measuring those
failure modes and full-document accuracy.
