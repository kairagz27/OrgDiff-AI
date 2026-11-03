# Frontend verification — 2026-11-03

Verified on the user's Windows 11 computer with Node 24.22.1, pnpm 11.25.0 and installed Google Chrome 156. No browser or large model was downloaded.

- `pnpm build`: TypeScript project checks and Vite production bundle passed. Organizational diagram loads in its own chunk (188 KB); main bundle 392 KB before gzip.
- `pnpm test`: **33 passed**, 8 files. Covers API multipart/error handling, configured upload limits, malformed snapshot editing, input/result cache invalidation, report freshness, zero-finding reports, exact-method job retry, citation validation, safe rendering of document markup and findings review/filtering. Test doubles are confined to automated tests.
- `ORGDIFF_UI_URL=http://127.0.0.1:8000 pnpm test:e2e`: **3 passed**, 17.9 seconds, against the frozen release production frontend and real FastAPI backend on the same origin. `ORGDIFF_CHROME_PATH` was unset; installed Chrome was discovered automatically.
- `pnpm audit --json`: **0 vulnerabilities**, 303 dependencies reported. See `evidence/dependency-audit.json`.
- Frontend design evidence checker: **passed** for `evidence/report.json`.

The real E2E creates a project through the UI, uploads before/after synthetic JSON documents, extracts and edits a snapshot, verifies recovery from a malformed JSON draft without data loss, runs TF-IDF comparison, opens a verified document block, confirms one finding, inspects a real insufficient-evidence finding, and downloads JSON/CSV. A second test checks 390x844 layout and keyboard navigation. The third exercises loading/empty/error states using explicit automated network fixtures, a real partially uploaded project with a long filename, modal focus and reduced motion.

Representative axe-core checks returned **zero WCAG A/AA violations** on desktop findings and mobile document views. Automated checks do not constitute complete manual WCAG certification. Screenshot artifacts are real browser captures at 1440x900 and 390x844, not image-generated mockups.

All screenshots in `evidence/` were refreshed during the final release browser run. In particular, `uncertainty-detail-desktop.png` shows the actual archive-function finding with the statement that incomplete after-documents do not prove removal; `comparison-desktop.png` displays the completeness of each side; `snapshot-editor-error-desktop.png` shows a real malformed-draft error with the draft retained. See [release review](REVIEW_V0.1.0.md) for the concrete fixes and their limits.

Local reproduction: start backend, then run `.\scripts\frontend.ps1 test:e2e` from the repository root. The test configuration starts Vite automatically. On Windows it discovers existing Google Chrome or Microsoft Edge in standard installation directories, so no browser download is required. These tests used Google Chrome 156 at `C:\Program Files\Google\Chrome\Application\chrome.exe`. `ORGDIFF_CHROME_PATH` remains an optional explicit executable override; if no installed browser is found, Playwright falls back to its usual Chromium installation.

To verify the production build instead of Vite, set `$env:ORGDIFF_UI_URL = 'http://127.0.0.1:8000'` before the same command. A final run also verified automatic browser discovery with `ORGDIFF_CHROME_PATH` unset. Vite's local server may remain available separately.

## Model-free CI workflow proof

The browser flow does not require Qwen for structured JSON import and TF-IDF comparison. It reads actual `/api/llm/health` and checks that the visible model badge matches available **or** unavailable state; it never skips the workflow because inference is offline. `ORGDIFF_EXPECT_MODEL_AVAILABLE=true|false` optionally asserts the environment's expected availability. Real Qwen extraction remains a separate hardware-dependent validation.

A separate local API on port **8002**, with its own fresh SQLite database/document directory and `LLM_BASE_URL=http://127.0.0.1:9/v1`, returned actual model availability `false`. With `ORGDIFF_EXPECT_MODEL_AVAILABLE=false` and `ORGDIFF_CAPTURE_EVIDENCE=false`, **all three E2E tests passed in 16.7 seconds; none were skipped**. This locally reproduces the model-free CI conditions; it is not a claim that GitHub Actions has already run. No model process was stopped or downloaded.

`ORGDIFF_CAPTURE_EVIDENCE=false` suppresses all curated screenshot and axe JSON writes while retaining their behavioral/accessibility assertions. Playwright failure traces/reports may still be written to its ignored test-output directories. SHA256 fingerprints before and after the model-free run matched for **all 22 files** in `frontend/evidence/`; the release screenshots and report remain from the real-model environment. Local proof is stored in ignored `.local/ci-browser-proof.json`.
