# Frontend verification — 2026-11-03

Verified on the user's Windows 11 computer with Node 24.22.1, pnpm 11.25.0 and installed Google Chrome 156. No browser or large model was downloaded.

- `pnpm build`: TypeScript project checks and Vite production bundle passed. Organizational diagram loads in its own chunk (187 KB); main bundle 387 KB before gzip.
- `pnpm test`: **11 passed**, 3 files. Covers API multipart/error handling, preflight file validation and findings filtering/details/empty state. Test doubles are confined to automated tests.
- `ORGDIFF_UI_URL=http://127.0.0.1:8000 pnpm test:e2e`: **3 passed**, 13.2 seconds, against the production frontend and real FastAPI backend on the same origin.
- `pnpm audit --json`: **0 vulnerabilities**, 303 dependencies reported. See `evidence/dependency-audit.json`.
- Frontend design evidence checker: **passed** for `evidence/report.json`.

The real E2E creates a project through the UI, uploads before/after synthetic JSON documents, extracts and edits a snapshot, runs TF-IDF comparison, opens a verified document block, confirms one finding, and downloads JSON/CSV. A second test checks 390x844 layout and keyboard navigation. The third exercises loading/empty/error states using explicit automated network fixtures, a real partially uploaded project with a long filename, modal focus and reduced motion.

Representative axe-core checks returned **zero WCAG A/AA violations** on desktop findings and mobile document views. Automated checks do not constitute complete manual WCAG certification. Screenshot artifacts are real browser captures at 1440x900 and 390x844, not image-generated mockups.

Local reproduction: start backend, then run `.\scripts\frontend.ps1 test:e2e` from the repository root. The test configuration starts Vite automatically. On Windows it discovers existing Google Chrome or Microsoft Edge in standard installation directories, so no browser download is required. These tests used Google Chrome 156 at `C:\Program Files\Google\Chrome\Application\chrome.exe`. `ORGDIFF_CHROME_PATH` remains an optional explicit executable override; if no installed browser is found, Playwright falls back to its usual Chromium installation.

To verify the production build instead of Vite, set `$env:ORGDIFF_UI_URL = 'http://127.0.0.1:8000'` before the same command. A final run also verified automatic browser discovery with `ORGDIFF_CHROME_PATH` unset. Vite's local server may remain available separately.
