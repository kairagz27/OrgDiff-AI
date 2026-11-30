# Changelog

## 0.1.1 — 2026-11-30

- Present the product with a walkthrough, real screenshots and documented
  evaluation limits. Add AGPL-3.0-only licensing and a security reporting policy.
- Require a real normalized text match before skipping semantic adjudication.
  Empty normalized strings no longer count as exact matches.
- Use the effective upload limit consistently in API settings and validation.
  Align the llama.cpp launcher with the configured local model, port and context.
- Keep loading, error and empty UI states distinct in the demo and workspace.

See the [release notes](docs/RELEASE_NOTES_v0.1.1.md) for verification and limits.

## 0.1.0 — 2026-11-03

Experimental local organizational-change review with source evidence and human
verification. This portfolio release hardens inference uncertainty, document
parsing, output contracts and UI recovery; adds a sealed 96-case multilingual
challenge, reproducible audits and Windows CI; and retains measured limitations.

See [release notes](docs/RELEASE_NOTES_v0.1.0.md) for executed checks, initial/repeated
evaluation results and known risks. The prepared local tag/archive do not imply a
new remote publication or a hosted CI pass.
