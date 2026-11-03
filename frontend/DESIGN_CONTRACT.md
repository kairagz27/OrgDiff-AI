# Product interface contract

The primary surface is an analyst's workspace, in Russian, for uploading before/after organizational documents, checking extracted evidence and reviewing changes. The first viewport exposes actual saved projects and the primary action, “Новый анализ”. There are no seeded findings, fabricated statistics or model responses in the frontend.

Visual direction follows the user's supplied reference: warm editorial restraint with cream (#f6f3ed), dark brown text, terracotta primary actions and locally bundled Inter/Lora. A quiet side rail keeps project navigation stable; paired Before/After panels make the comparison legible. Findings use colored category markers without relying on color alone.

Target viewports: **1440x900** desktop and **390x844** mobile. The side rail becomes a compact mobile navigation bar; paired columns stack; long source quotations and entity names wrap. Every form has visible labels, keyboard focus, disabled/pending feedback and error recovery. Dialogs use Radix focus management. Reduced-motion preference disables movement.

## Content states

| State | Trigger | Visible response | Next action |
|---|---|---|---|
| Loading | API query or durable job pending | Skeleton or persisted stage and progress | Wait; navigate elsewhere without losing job |
| Empty | No projects, documents or findings | Explain missing input with relevant primary action | Create, upload or extract |
| Error | Failed API request, invalid file or failed job | Specific accessible error, retained inputs | Retry after correcting the cause |
| Partial | One side missing or incomplete extraction | Display available documents/entities and completeness warning | Upload, extract, review completeness |
| Success | Saved project, extraction or analysis completes | Saved server data and outcome | Review entities/findings or export |
| Permission | Local single-user app; no permission UI | Not applicable to app roles; offline/server boundary reported as error | Run backend locally |

## Verification

Rendered screenshots and state/accessibility observations are recorded in `evidence/` after the application can run. Source inspection does not count as rendered verification.
