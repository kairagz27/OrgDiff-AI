import io
import time
import zipfile
from pathlib import Path

import pytest
from app.config import Settings
from app.main import create_app
from app.models import Document, FindingRecord, Job, Snapshot
from fastapi.testclient import TestClient
from sqlalchemy import select, update

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def app(tmp_path):
    settings = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'test.db'}",
                        data_dir=tmp_path / "uploads", worker_enabled=False)
    return create_app(settings, initialize_database=True)


@pytest.fixture
def client(app):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        yield client


def finish(client, app, job):
    assert job.status_code == 202, job.text
    assert app.state.worker.run_once()
    result = client.get(f"/api/jobs/{job.json()['id']}").json()
    assert result["status"] == "completed", result
    return result


def analyzed_demo(client, app):
    response = client.post("/api/projects/demo")
    assert response.status_code == 201, response.text
    project = response.json()
    for side in ("before", "after"):
        finish(client, app, client.post(f"/api/projects/{project['id']}/extract", json={"side": side}))
    finish(client, app, client.post(f"/api/projects/{project['id']}/analyze", json={"method": "tfidf"}))
    return project


def test_health_and_input_validation(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.post("/api/projects", json={"name": " "}).status_code == 422
    assert client.post("/api/projects", json={"name": "Test", "injected": True}).status_code == 422
    assert client.get("/api/projects/missing").status_code == 404
    assert "llm_api_key" not in client.get("/api/settings").json()


def test_loopback_and_cross_site_boundary(client):
    assert client.get("/api/projects", headers={"Host": "evil.example"}).status_code == 400
    assert client.post("/api/projects", json={"name": "Test"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/projects", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post("/api/projects", json={"name": "Test"}, headers={"Origin": "http://localhost:5173"}).status_code == 201


def test_upload_validation_and_no_path_traversal(client):
    project_id = client.post("/api/projects", json={"name": "Test"}).json()["id"]
    url = f"/api/projects/{project_id}/documents"
    for filename, data in [("../secret.json", b"{}"), ("script.exe", b"MZ"), ("fake.pdf", b"not pdf"), ("broken.docx", b"PKbroken"), ("empty.csv", b"")]:
        result = client.post(url, data={"side": "before"}, files={"file": (filename, data)})
        assert result.status_code == 400, result.text
    assert client.post(url, data={"side": "maybe"}, files={"file": ("okay.json", b"{}")}).status_code == 422


def test_macro_and_zip_bomb_rejected(client):
    project_id = client.post("/api/projects", json={"name": "Test"}).json()["id"]
    for name, data in [("word/vbaProject.bin", b"macro"), ("../outside.xml", b"bad"), ("huge.xml", b"0" * 2_000_000)]:
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
            zipped.writestr(name, data)
        result = client.post(f"/api/projects/{project_id}/documents", data={"side": "before"}, files={"file": ("bad.docx", archive.getvalue())})
        assert result.status_code == 400, result.text


def test_end_to_end_upload_extract_analyze_review_export_and_delete(client, app):
    project = analyzed_demo(client, app)
    project_id = project["id"]
    docs = client.get(f"/api/projects/{project_id}/documents").json()
    assert len(docs) == 2
    assert docs[0]["blocks"][0]["document_id"] == docs[0]["id"]
    snapshots = client.get(f"/api/projects/{project_id}/snapshots").json()
    assert snapshots["before"]["departments"] and snapshots["after"]["responsibilities"]
    assert snapshots["after"]["coverage"] == "partial"
    findings = client.get(f"/api/projects/{project_id}/findings").json()
    assert findings
    blocks = {b["id"]: b for d in docs for b in d["blocks"]}
    for finding in findings:
        for ref in finding["evidence"]:
            assert ref["quote"] in blocks[ref["block_id"]]["text"]
    reviewed = client.patch(f"/api/findings/{findings[0]['id']}", json={"review_status": "confirmed", "review_note": "Проверено человеком"})
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "confirmed"
    export = client.get(f"/api/projects/{project_id}/export?format=json")
    assert export.json()["findings"]
    assert "attachment" in export.headers["content-disposition"]
    assert client.get(f"/api/projects/{project_id}/export?format=csv").text.startswith("\ufeffcategory")
    original = client.get(f"/api/projects/{project_id}/documents/{docs[0]['id']}/download")
    assert original.status_code == 200 and original.json()
    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404
    assert not list(app.state.settings.data_dir.glob("*"))
    with app.state.sessions() as db:
        for table in (Document, FindingRecord, Snapshot, Job):
            assert db.scalar(select(table)) is None


def test_edited_snapshot_rejects_fabricated_evidence_and_invalidates_results(client, app):
    project = analyzed_demo(client, app)
    url = f"/api/projects/{project['id']}/snapshots"
    snapshot = client.get(url).json()["before"]
    snapshot["responsibilities"][0]["source_references"][0]["quote"] = "FABRICATED QUOTE"
    assert client.put(url + "/before", json=snapshot).status_code == 400
    snapshot = client.get(url).json()["before"]
    snapshot["coverage"] = "complete"
    assert client.put(url + "/before", json=snapshot).status_code == 200
    assert not client.get(f"/api/projects/{project['id']}/findings").json()


def test_persisted_job_claim_and_expired_lease_recovery(client, app):
    project_id = client.post("/api/projects/demo").json()["id"]
    job = client.post(f"/api/projects/{project_id}/extract", json={"side": "before"}).json()
    assert client.post(f"/api/projects/{project_id}/extract", json={"side": "after"}).status_code == 409
    assert client.delete(f"/api/projects/{project_id}").status_code == 409
    first_id, first_token = app.state.worker.claim()
    assert first_id == job["id"]
    assert app.state.worker.claim() is None
    with app.state.sessions.begin() as db:
        db.execute(update(Job).where(Job.id == first_id).values(lease_until=time.time() - 1))
    second_id, second_token = app.state.worker.claim()
    assert second_id == first_id and second_token != first_token
    app.state.worker.process(first_id, first_token)
    assert client.get(f"/api/jobs/{first_id}").json()["status"] == "running"
    app.state.worker.process(second_id, second_token)
    assert client.get(f"/api/jobs/{first_id}").json()["status"] == "completed"


def test_csv_formula_injection_escaped(client, app):
    project = analyzed_demo(client, app)
    with app.state.sessions.begin() as db:
        finding = db.scalar(select(FindingRecord).where(FindingRecord.project_id == project["id"]))
        finding.data = finding.data | {"title": "=HYPERLINK(\"malicious\")"}
    exported = client.get(f"/api/projects/{project['id']}/export?format=csv").text
    assert "'=HYPERLINK" in exported


def test_llm_cloud_endpoints_rejected():
    with pytest.raises(ValueError, match="loopback"):
        Settings(_env_file=None, llm_base_url="https://api.example.com/v1")


def test_request_limit_without_content_length(tmp_path):
    limited = create_app(Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'limit.db'}",
                                  data_dir=tmp_path / "uploads", worker_enabled=False, max_upload_mb=1), initialize_database=True)
    with TestClient(limited, base_url="http://127.0.0.1") as client:
        result = client.post("/api/projects", content=iter([b"x" * 1_100_000, b"x" * 1_100_000]),
                             headers={"Content-Type": "application/json"})
        assert result.status_code == 413


def test_job_failure_is_persisted_and_bounded_recovery(client, app, monkeypatch):
    from app import extraction

    project_id = client.post("/api/projects/demo").json()["id"]
    job_id = client.post(f"/api/projects/{project_id}/extract", json={"side": "before"}).json()["id"]

    def fail(*args, **kwargs):
        raise ValueError("Controlled parser failure")

    monkeypatch.setattr(extraction, "extract_snapshot", fail)
    assert app.state.worker.run_once()
    result = client.get(f"/api/jobs/{job_id}").json()
    assert result["status"] == "failed" and result["error"] == "Controlled parser failure"
    with app.state.sessions.begin() as db:
        db.execute(update(Job).where(Job.id == job_id).values(status="running", attempts=3, lease_until=time.time() - 1))
    assert app.state.worker.claim() is None
    result = client.get(f"/api/jobs/{job_id}").json()
    assert result["status"] == "failed" and "трижды" in result["error"]


def test_review_cannot_race_queued_reanalysis(client, app):
    project = analyzed_demo(client, app)
    findings = client.get(f"/api/projects/{project['id']}/findings").json()
    job = client.post(f"/api/projects/{project['id']}/analyze", json={"method": "tfidf"})
    assert job.status_code == 202
    response = client.patch(f"/api/findings/{findings[0]['id']}", json={"review_status": "confirmed"})
    assert response.status_code == 409
    assert client.get(f"/api/projects/{project['id']}/findings").json()[0]["review_status"] == "pending"
