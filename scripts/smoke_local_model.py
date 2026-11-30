"""Real local Qwen extraction of committed, entirely fictional Word fixtures.

Run from the repository root with the project virtual environment. No mock,
model download or private document is used. --full exercises headed documents.
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from app.config import Settings
from app.extraction import extract_snapshot, validate_snapshot_sources
from app.ingestion import ingest_bytes
from app.llm import get_provider

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full", action="store_true", help="Exercise both multi-role Word fixtures"
    )
    parser.add_argument("--output", type=Path, help="Write the run report outside the archived evidence")
    args = parser.parse_args()
    provider = get_provider(Settings(_env_file=ROOT / ".env"))
    health = provider.health()
    if not health["available"] or not health["model_available"]:
        raise SystemExit(
            "The configured local model must be running; no test provider is substituted."
        )
    names = ["sever_before.docx", "sever_after.docx"] if args.full else ["qwen_smoke.docx"]
    output = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "real_local_model": True,
        "provider": provider.provider,
        "model": provider.model,
        "seed": 42,
        "thinking": False,
        "documents": [],
    }
    failed = False
    for filename in names:
        started = time.perf_counter()
        side = "after" if "after" in filename else "before"
        blocks = ingest_bytes((ROOT / "demo" / filename).read_bytes(), filename, f"smoke-{side}")
        try:
            snapshot = extract_snapshot(blocks, side, provider)
            validate_snapshot_sources(snapshot, blocks)
            refs = [
                ref
                for entity in [
                    *snapshot.departments,
                    *snapshot.positions,
                    *snapshot.responsibilities,
                    *snapshot.reporting_relationships,
                ]
                for ref in entity.source_references
            ]
            record = {
                "document": filename,
                "elapsed_seconds": time.perf_counter() - started,
                "source_block_count": len(blocks),
                "department_count": len(snapshot.departments),
                "position_count": len(snapshot.positions),
                "responsibility_count": len(snapshot.responsibilities),
                "source_reference_count": len(refs),
                "source_reference_valid_rate": 1.0 if refs else None,
                "snapshot": snapshot.model_dump(mode="json"),
            }
            if not snapshot.responsibilities:
                failed = True
        except ValueError as exc:
            record = {
                "document": filename,
                "elapsed_seconds": time.perf_counter() - started,
                "error": str(exc),
            }
            failed = True
        output["documents"].append(record)
        print(
            json.dumps({k: v for k, v in record.items() if k != "snapshot"}, ensure_ascii=False),
            flush=True,
        )
    output["inference_latencies_seconds"] = provider.latencies
    output["smoke_passed"] = not failed
    destination = args.output or ROOT / ".local" / (
        "docx-extraction.json" if args.full else "qwen-smoke.json"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
