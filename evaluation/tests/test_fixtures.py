from pathlib import Path

import pytest
from app.extraction import extract_snapshot, validate_snapshot_sources
from app.ingestion import ingest_bytes

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("side", ["before", "after"])
@pytest.mark.parametrize("extension", ["json", "csv", "xlsx"])
def test_real_synthetic_structured_files_preserve_hierarchy_and_evidence(side, extension):
    path = ROOT / "demo" / f"sever_{side}.{extension}"
    blocks = ingest_bytes(path.read_bytes(), path.name, "fixture-test")
    snapshot = extract_snapshot(blocks, side)
    assert len(snapshot.departments) == 5
    assert len(snapshot.positions) == 6
    assert snapshot.responsibilities
    assert not snapshot.warnings
    assert any(role.title == "Генеральный директор" for role in snapshot.positions)
    assert sum(role.reports_to_position_id is not None for role in snapshot.positions) == 5
    assert snapshot.coverage == "partial"
    validate_snapshot_sources(snapshot, blocks)
