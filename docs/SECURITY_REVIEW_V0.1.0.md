# OrgDiff AI v0.1.0 security and runtime review

Reviewed on 2026-11-03 against the existing local MVP and the working release changes. This is an application security review with executable regressions, not a penetration-test certification or a claim that arbitrary documents are safe to parse.

## Scope and trust boundaries

The review covered document ingestion, local inference transport/configuration, the FastAPI browser boundary, stored files and database transactions, SQLite job recovery and output fencing. `security-review` and `change-impact` instructions were applied. The release evaluation's sealed case file was neither opened nor used to select fixes. The new security tests use independent synthetic inputs; model transports are mocked only in tests. One proxy test uses an ephemeral HTTP server bound to `127.0.0.1`, without contacting the installed Qwen server.

Documents, model responses, file names and browser requests are untrusted. The local filesystem, application configuration and the process chosen as the inference server remain part of the user's trusted environment. The supported deployment is one local API process, a local database, and a local inference server. Browser origin checks do not authenticate other processes running as the same Windows user.

## Findings and disposition

| ID | Priority | Reproducible defect in the initial MVP | Release disposition |
| --- | --- | --- | --- |
| SEC-01 | P1 | XLSX `iter_rows()` had no width or total-cell bound. A small sparse workbook with a cell at `XFD20000` describes 327,680,000 iterator slots despite satisfying the 20,000-row limit. The text limit ran after extraction. | Fixed: preflight actual worksheet XML coordinates and declared dimensions before openpyxl, with width, cumulative row/cell and sheet limits. Reject inconsistent dimensions; support omitted dimensions without silently truncating data. |
| SEC-02 | P1 | ZIP uncompressed-size limits did not bound individual XML parts or reject DTD declarations before Office libraries created object graphs. Word `Row.cells` expands attacker-controlled merged spans and follows vertical merge chains. | Fixed: bounded XML preflight, DTD/entity declaration rejection, and physical Word XML cell reading without merged-cell expansion. No XML fetch or macro execution is introduced. |
| SEC-03 | P2 | The one-million-character extraction check ran after all pages/rows were collected. XLSX duplicate/empty headings could overwrite values in a dictionary; `value or ''` also lost numeric zero. CSV excess columns were silently discarded. Deep document JSON could escape as `RecursionError`; a corrupt PDF with a valid signature raised a native `FileDataError` outside the validation boundary. | Fixed: incremental text/block limits, bounded tabular cells, preservation of unstructured cells and zero, rejection of ambiguous structured columns, and validation errors for deeply nested or corrupt input. A PDF regression proves extraction stops before later pages once the limit is exceeded. |
| SEC-04 | P2 | `store_document()` wrote a file before database registration/invalidation. An exception inside that helper, or a partial filesystem write, occurred before callers could register the path for cleanup. | Fixed: exclusive file creation with helper-level cleanup on partial writes and registration/invalidation errors. Existing caller cleanup on database commit failure is retained and tested. |
| SEC-05 | P2 | Inference replies were eagerly buffered by `client.post()` before structured-output checks. Model output-token settings alone do not bound an HTTP response from a misconfigured server. | Fixed: stream and bound response bytes before JSON decoding, including health requests; reject unexpected HTTP compression before decompression. Redirect following and environment proxies remain disabled. |
| SEC-06 | P2 | A non-ASCII Content-Length such as superscript two passed `isdigit()` but failed `int()`, yielding a server error. Excessively nested HTTP JSON also produced a server error. | Fixed: ASCII decimal validation and a client-error response for excessive JSON nesting. The ASGI body limit still counts actual bytes when Content-Length is missing or dishonest. |
| SEC-07 | P2 | Invalid inference ports and impossible context/output budgets were accepted at configuration time and failed later during requests. | Fixed: validate endpoint ports/control characters and reserve at least 512 context tokens beyond the configured output budget. This character-based prompt guard is not an exact tokenizer. |

The document changes retain the existing API response shapes and persisted schemas. The intended compatibility change is earlier rejection of oversized or ambiguous input, plus a 400 response for excessively nested JSON instead of 500. No database migration, new service or additional runtime package is needed for these fixes.

## Enforced ingestion and transport limits

| Surface | Limit |
| --- | --- |
| Raw upload | Configured API limit, 15 MiB by default; parser hard limit 20 MiB |
| Office archive | 5,000 entries, 60 MiB declared uncompressed data, compression ratio at most 200 |
| Office XML | 8 MiB per XML/relationship part; 20 MiB cumulative XML; DTD/entity declarations rejected |
| Extracted text | 1,000,000 characters, checked as fragments are added; 20,000 source fragments |
| XLSX | 32 worksheets, 256 columns, 20,000 cumulative rows, 250,000 physical or declared rectangular cells |
| Table cell | 32,767 characters |
| PDF | Text layer required; at most 500 pages; cumulative text checked per page |
| Local inference HTTP response | 2 MiB raw bytes; identity content encoding; no redirect following or environment proxy |

Read-only openpyxl operation relies on worksheet dimensions supplied by the file; the XML preflight checks those declarations against actual coordinates before iteration. See the [openpyxl optimized-mode documentation](https://openpyxl.readthedocs.io/en/stable/optimized.html). HTTPX provides a streaming response API so a caller can check and bound data before consuming an entire body; the adapter uses that API. See the [HTTPX streaming documentation](https://www.python-httpx.org/quickstart/#streaming-responses).

## Existing controls verified by regressions

- Local API origin/Host checks reject foreign sites, null origins, cross-site Fetch Metadata, and rebinding-style Host names. This is a browser boundary for a local tool; there are no user accounts or multi-user authorization claims.
- Inference configuration is loopback-only. A redirect test proves the document and synthetic bearer key are sent to the original local URL only. A separate real loopback HTTP test succeeds with deliberately unusable HTTP/ALL proxy environment variables, demonstrating environment proxies are ignored.
- The API response excludes the inference key; application logging omits parser/model exception tracebacks and reasoning fields. The model adapter validates structured output rather than returning arbitrary model JSON.
- Stored filenames are generated identifiers, not client paths. Reads and deletes require the resolved parent to equal the configured document directory. Existing tests cover upload traversal, macro payloads, ZIP traversal and source-reference fabrication.
- Database output replacement and the worker-token guard share one transaction. A new regression changes the token during extraction and verifies the obsolete worker cannot commit a snapshot. A second application instance recovers an expired persisted claim and completes the job.
- SQLite foreign keys, WAL and busy timeout remain enabled. Live claims are not reset merely because another application instance starts. The default 120-second lease and 10-second heartbeat bound normal crash recovery; tests use an expired timestamp instead of waiting two minutes.

## Validation actually run

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/test_security_release.py -q
.\.venv\Scripts\python.exe -m pytest backend/tests/test_pipeline.py backend/tests/test_api.py -q
.\.venv\Scripts\ruff.exe check backend/tests/test_security_release.py backend/app/ingestion.py backend/app/llm.py backend/app/main.py backend/app/services.py backend/app/config.py
```

At this review checkpoint: **35 new security regressions passed**, **57 existing API/pipeline tests passed**, and the listed Ruff check passed. The installed Starlette test client emits a deprecation warning about its HTTPX adapter; this is recorded rather than hidden. These commands make no request to Qwen and do not measure prompt-injection resistance of the real model. The release's separately coordinated real-model checks and final complete test totals belong in the final verification report.

## Remaining boundaries and recovery limitations

- Per-file limits and XML preflight reduce known expansion paths. PyMuPDF and Office libraries still run in the application process; a single malformed native-parser operation has no separate process-level memory or CPU sandbox. Cumulative PDF text limits are checked after each page's native text extraction. No claim of complete denial-of-service isolation is made.
- Upload cleanup covers ordinary Python/filesystem/database exceptions. A hard process or power failure between file creation and database commit can still leave an unregistered file. Database commits and filesystem deletes are not one atomic transaction; a locked file or filesystem failure after a committed delete requires local cleanup. Automatic orphan garbage collection and secure erasure are not implemented. SQLite/WAL, backups and OS storage may retain historical data after logical deletion.
- Limits are per file/workbook, not a global disk quota. The configuration currently permits a requested API upload limit above the parser's fixed 20 MiB cap; the parser remains the stricter boundary and will reject such a file. Use the default or a configured limit no greater than 20 MiB.
- The Windows model launcher now generates a cryptographically random project-local bearer key when missing, saves it only in ignored `.env`, preserves other configuration and reuses an existing key. It passes `--api-key` without printing the value. A Windows regression exercises that lifecycle with a temporary environment and a mocked process launcher; it does not launch a model or change the current installation's key. Alternative local runtimes configured directly still need their own browser-access protection; loopback binding alone is not authentication.
- Treating document text as data, constraining JSON and verifying exact source substrings does not prove semantic entailment. A source can contain malicious instructions or false claims. The model has no tool execution capability through this adapter, but extracted ownership and organizational conclusions still require human review. Real-model prompt-injection measurements are separate from these deterministic transport/parser tests.
- The persistent queue is for a single API process on one machine. It is not a distributed queue and does not promise exactly-once inference. The token fence protects committed outputs; a request already running on a local inference server may continue until its timeout after ownership is lost.

## Change impact and rollback

The affected call paths are upload/demo import → ingestion → stored blocks; settings → provider construction → health/JSON requests; and HTTP request middleware → API routes. Frontend fields and endpoint paths are unchanged. Existing document bytes and stored snapshots are not rewritten by these fixes. Files that now exceed the new limits fail validation and should be reduced or split before import.

The release can be rolled back by returning to the prior code and dependency lock while keeping the same database schema. Do not execute database downgrade commands for this code-only change. Keep a local copy of confidential documents before manual storage recovery; never include uploaded files, `.env`, SQLite data or model weights in Git. No rollback or destructive storage operation was executed during this review.
