# Frontend release review — v0.1.0

Scope: local React interface, API contract interpretation, evidence and uncertainty, human review, input editing, recovery and responsive behavior. No matching algorithm, prompt, model configuration or benchmark result was changed by the frontend review.

## Fixed issues

| Severity | Finding and effect | Fix and regression evidence |
|---|---|---|
| P1 | Syntactically valid but malformed snapshot JSON, such as `{}`, crashed the form when switching from JSON back to fields. Clicking the selected JSON tab could also overwrite unsaved JSON. | `src/lib/snapshot.ts:32` checks the render shape and side before a mode switch or submit; `DocumentsPanel.tsx:53` preserves the selected mode and user text. Parser tests and a component regression verify retained invalid text, visible error and no API submission. The API remains authoritative for references and domain invariants. |
| P1 | Deleting or adding input documents invalidated backend findings while a previously visited findings view could retain cached results. | `DocumentsPanel.tsx:29` refreshes the findings query with the document/snapshot/project queries. A component test observes the old finding count become zero after a successful delete. Snapshot saves also refresh project metadata. |
| P2 | A successful analysis producing zero findings appeared indistinguishable from one never run, and its export links were hidden. | `src/lib/analysis-state.ts:4`, `ProjectWorkspace.tsx:38` and `FindingsPanel.tsx:20` distinguish a completed report from an unrun or stale analysis. Completed zero-finding reports can be exported; input edits invalidate the completion indicator. Unit/component tests cover both freshness and zero-result export. |
| P2 | Previous findings remained reviewable during a new job, despite backend mutation locking. | `FindingsPanel.tsx:22` labels previous results; review buttons and note editing are disabled while a job is active. API locking remains necessary for another browser or an external request. |
| P2 | A failed durable job had no explicit retry action preserving the failed job's original method and side. | `ProjectWorkspace.tsx:28` retries the job kind/side/method rather than the current selector default. Job error display now offers that explicit action, and failed data queries offer refetch. Regression verifies an `exact` failure retries `exact` when the selector still defaults to `hybrid`. |
| P2 | Source preview used a green badge when a block existed without rechecking the displayed quote and metadata. | `ProjectWorkspace.tsx:45` now also requires exact quote inclusion and matching document identity/name/location. A deliberate malformed-response component test confirms that an existing block with an absent quote gets a warning. |
| P2 | The upload UI claimed and enforced a hardcoded 15 MB limit even when backend configuration changed. | `DocumentsPanel.tsx:18` reads `max_upload_mb` from settings. While unknown, the UI says the server checks size. Tests cover a configured 2 MB limit and authoritative server fallback. |
| P2 | The comparison view displayed both trees without exposing each snapshot's completeness. | `StructurePanel.tsx:14` now displays the complete/partial state on each side, including the warning that absent information does not prove removal. The explicit human completeness checkbox is retained. |

## Findings that did not require a code change

- The interface does not display cosine similarity as a probability or confidence percentage. `similarity: 1` with tentative evidence still renders a tentative label; this has a regression test.
- Confidence/evidence state and human review state remain separate. Confirming a finding does not relabel the model's evidence as statistically calibrated certainty.
- Source quotations and document metadata render as React text nodes, not HTML. A security regression renders `<img onerror>` and `<script>` strings as visible text without creating those DOM elements.
- Shared ownership is explicitly labelled in the structure view. The findings notice warns that overlapping functions may be legitimate collaboration.
- No cloud requests, external fonts or browser download were added. Existing Windows Chrome/Edge discovery is retained.

## Verification

After the fixes, **33 tests in eight frontend files passed**, and TypeScript plus the production Vite build passed. Main bundle is approximately 392 KB and the lazily loaded diagram chunk 188 KB before compression.

Final same-origin Playwright passed **3/3 tests in 17.9 seconds** against the frozen backend on port 8000, with automatic discovery of installed Chrome. Refreshed screenshots and representative axe checks are recorded in `VERIFICATION.md` and `evidence/report.json`. Screenshots from intentionally controlled loading/empty/error test responses remain explicitly identified as automated state fixtures; comparison, findings, source detail and uncertainty captures use actual persisted analysis of the fictional demo documents. The JSON editor screenshot uses a real intentionally invalid user draft, with no fabricated model response.

## Limits

The client JSON guard protects rendering and submission shape; backend Pydantic validation remains responsible for entity links, quotations, duplicate identifiers and all semantic invariants. Report freshness uses persisted job/project timestamps and the presence of both snapshots; the API does not expose a separate snapshot-revision identifier for the UI. Accessibility checks cover representative viewports and states and are not full manual WCAG certification. The local MVP still has no job cancellation control or multi-user collaboration UI.
