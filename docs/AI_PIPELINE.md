# AI / ML pipeline

| Stage | Input → output | Main invariant |
| --- | --- | --- |
| Ingestion | File bytes → source blocks | Each block retains document identity and a real page, row or block location. |
| Chunking | Source blocks → bounded pieces | Chunk text remains an exact original substring; source identity survives splitting. |
| Extraction | Structured records or Qwen JSON → snapshot | Entities and relationships pass Pydantic and graph checks. |
| Normalization | Original text → comparison keys | Original wording and evidence remain unchanged. |
| Candidate matching | Old/new responsibilities → scored pairs | Exact and TF-IDF scores are similarity measures, never confidence percentages. |
| LLM adjudication | Ambiguous candidate + source facts → structured verdict | Only local inference is allowed; unavailable or invalid inference becomes a visible error. |
| Verification | Snapshot/findings + source blocks → accepted records | Document, block, location and quotation must exist. |
| Findings | Accepted changes → persistence and UI | Review status starts pending and remains a human action. |

## Input routes

JSON imports a typed snapshot shape. Supplied evidence links are not trusted: ingestion creates references to the actual imported entity text. CSV and XLSX recognize `department`, `position`, `responsibility` and optional `description`, `parent_department`, `reports_to`, `ownership` columns. These structured routes are deterministic and are labeled as such. They are not reported as Qwen extraction.

PDF and DOCX text, and nonstandard tabular content, go through local structured extraction. Extraction instructions treat document text as untrusted data and prohibit inventing absent facts. The returned JSON is validated before it can become a snapshot. A scan without a text layer does not become an empty successful analysis.

DOCX parsing retains Word heading context, including department and role headings, rather than treating each duty paragraph as an unrelated request. References still point to actual extracted sections. Very long sections remain subject to bounded context; the application exposes rejected or unsupported facts as warnings instead of claiming complete extraction.

## Matching

Normalized exact matching establishes a cheap baseline. Character n-gram TF-IDF plus cosine ranks lexical candidates. Local Qwen reviews disputed equivalence under a structured schema. Original text and quotations are retained throughout. No embedding model is automatically downloaded, and the generative Qwen model is not presented as an embedding model.

The MVP recognizes all eight finding categories: `REMOVED_FUNCTION`, `DUPLICATED_FUNCTION`, `TRANSFERRED_FUNCTION`, `ADDED_FUNCTION`, `RENAMED_ROLE`, `STRUCTURAL_CHANGE`, `POTENTIAL_CONFLICT`, `INSUFFICIENT_EVIDENCE`. Category support does not imply perfect recall for every possible merge, split, paraphrase or contradiction.

An unmatched old duty is a removal candidate only under explicitly complete after coverage. Partial coverage produces insufficient evidence. Shared ownership is not automatically a violation. Exclusive overlapping authority can raise a duplication or conflict hypothesis. Role rename uses responsibility continuity rather than a title string alone.

Complete document coverage is insufficient when inference itself is incomplete: semantic uncertainty, an exhausted request budget or an unsuccessful bounded shortlist produces an explicit review requirement. Every semantic response must supply equivalent, conflict and needs_review flags; defaults cannot hide omitted model fields. The release benchmark still observed poor ambiguous-case review behavior, so this contract is not a claim that Qwen abstains reliably.

## Evidence and uncertainty

Source verification checks stored block identity, document identity, location and an exact quote substring. This prevents fabricated URLs, page numbers and quotations. It does not establish that every natural-language explanation follows logically from the quote. Human review remains necessary.

Confidence is a categorical evidence status (`supported`, `tentative`, `insufficient`). Cosine scores are shown separately as comparison scores. The application does not synthesize arbitrary confidence percentages.

## Inference operations

The provider supports local Ollama and OpenAI-compatible llama.cpp / LM Studio endpoints. “OpenAI-compatible” describes the local HTTP protocol; it does not call OpenAI services. Requests are bounded by context and output budgets, use non-thinking settings, have timeouts and a concurrency semaphore, and retry only a small set of temporary errors. Invalid/truncated JSON is a failure rather than a silent best-effort snapshot. Only duration/provider/model metadata is logged; reasoning traces do not enter reports.
