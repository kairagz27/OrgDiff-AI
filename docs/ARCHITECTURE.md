# Architecture

OrgDiff AI is a local decision-support application. It compares documented responsibilities and exposes hypotheses for human review. It does not make employment decisions.

```mermaid
flowchart LR
  U[Russian React interface] -->|localhost HTTP| API[FastAPI]
  API --> DB[(SQLite + SQLAlchemy)]
  API --> Files[Local uploaded files]
  DB --> Jobs[Durable job records]
  Jobs --> Worker[Bounded local worker]
  Worker --> Ingest[PDF / DOCX / XLSX / CSV / JSON]
  Ingest --> Source[Immutable located source blocks]
  Source --> Extract[Structured import or Qwen extraction]
  Extract --> Verify[Pydantic + graph + quotation checks]
  Verify --> Match[Normalized / TF-IDF candidates]
  Match --> LLM[Local Qwen3 ambiguous-pair review]
  LLM --> Findings[Verified findings]
  Findings --> DB
  Worker <-->|loopback only| Model[Existing GGUF inference server]
```

## Boundaries

`backend/app/schemas.py` defines validated domain records independently of HTTP and persistence. `ingestion.py` owns file parsing and immutable source blocks. `chunking.py` preserves original source identity during bounded splitting. `llm.py` implements a local-only provider interface. `extraction.py`, `matching.py` and `analysis.py` own extraction, candidate selection and change interpretation.

The API stores projects, documents, snapshots, normalized entity records, source references, jobs and findings through SQLAlchemy. Snapshot JSON retains the full validated graph and evidence; relational entity tables make the main domain records explicit. SQLite is the default so Docker is unnecessary. PostgreSQL can be selected through `DATABASE_URL` with the optional driver; this is a configuration route, not a claim of a completed production PostgreSQL load test.

The frontend uses TanStack Query to fetch server state and poll saved job progress. It receives actual persisted findings. It does not invent model output or ship a precomputed demo report.

## Job durability and limits

Analysis and extraction are durable jobs with queued/running/completed/failed state in the database. A bounded worker claims a job and persists progress, lease and error information. The implementation is a single-machine local queue, not a distributed message broker. A process crash does not erase the job record. Retry/recovery is bounded and does not disguise inference failure as success.

The default lease is 120 seconds and a separate heartbeat renews it every 10 seconds during inference. Recovery after a process crash can therefore take up to two minutes; a token guard prevents an expired worker from overwriting the replacement worker's outputs. Concurrent reanalysis and human review are serialized at the local API mutation boundary.

Jobs consume a fixed snapshot revision. Edits and file changes invalidate stale results so reviewers can distinguish old evidence from a current analysis. Long-running local inference is deliberately serialized by default to avoid exhausting an 8 GB GPU.

## Decisions

- Reuse the installed Qwen GGUF; never download a second large model automatically.
- Use strict typed records and deterministic provenance checks around an LLM rather than trust one end-to-end prompt.
- Keep exact and TF-IDF paths available when no model server is running. Unstructured extraction still requires the real model.
- Keep coverage partial unless a human explicitly marks a snapshot complete. Unmatched duties alone cannot prove disappearance.
- Preserve user review separately from the generated interpretation. A supported quotation is not calibrated confidence in the conclusion.

## Local deployment

Bind to `127.0.0.1`. This MVP has no multi-user authentication or authorization layer. Do not expose it on a LAN or public internet without adding identity, access control, TLS, upload isolation and a deployment threat model. These are product boundaries, not hidden cloud dependencies.
