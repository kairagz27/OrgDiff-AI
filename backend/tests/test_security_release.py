"""Adversarial v0.1.0 regressions; synthetic inputs and test transports only."""

import io
import re
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from app import ingestion, services
from app.config import Settings
from app.ingestion import DocumentError, ingest_bytes
from app.llm import LLMError, LocalLLMProvider
from app.main import create_app
from app.models import Document, Job, Snapshot
from fastapi.testclient import TestClient
from sqlalchemy import select, update


@pytest.fixture
def release_app(tmp_path):
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'release.db'}",
        data_dir=tmp_path / "documents",
        worker_enabled=False,
    )
    return create_app(settings, initialize_database=True)


@pytest.fixture
def release_client(release_app):
    with TestClient(
        release_app, base_url="http://127.0.0.1", raise_server_exceptions=False
    ) as client:
        yield client


def workbook_bytes(rows):
    from openpyxl import Workbook

    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def rewrite_zip(data, transform):
    result = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as source,
        zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for info in source.infolist():
            target.writestr(info.filename, transform(info.filename, source.read(info)))
    return result.getvalue()


def test_sparse_extreme_xlsx_rejected_before_loading_workbook(monkeypatch):
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.active.cell(20_000, 16_384, "Synthetic cell")
    output = io.BytesIO()
    workbook.save(output)

    def forbidden_load(*args, **kwargs):
        raise AssertionError("The 327,680,000-slot rectangle must fail XML preflight")

    monkeypatch.setattr("openpyxl.load_workbook", forbidden_load)
    with pytest.raises(DocumentError, match="столбцов"):
        ingest_bytes(output.getvalue(), "sparse.xlsx", "doc")


def test_xlsx_cannot_hide_cells_beyond_declared_dimensions():
    data = workbook_bytes(
        [["department", "position", "responsibility"], ["Finance", "Analyst", "Budget approval"]]
    )
    data = rewrite_zip(
        data,
        lambda name, content: (
            re.sub(rb'<dimension ref="[^"]+"\s*/>', b'<dimension ref="A1:A1"/>', content)
            if name == "xl/worksheets/sheet1.xml"
            else content
        ),
    )
    with pytest.raises(DocumentError, match="не соответствуют"):
        ingest_bytes(data, "forged.xlsx", "doc")


def test_xlsx_without_dimensions_is_read_and_numeric_zero_is_preserved():
    data = workbook_bytes(
        [
            ["department", "position", "responsibility", "description"],
            ["Finance", "Analyst", "Budget approval", 0],
        ]
    )
    data = rewrite_zip(
        data,
        lambda name, content: (
            re.sub(rb'<dimension ref="[^"]+"\s*/>', b"", content)
            if name == "xl/worksheets/sheet1.xml"
            else content
        ),
    )
    blocks = ingest_bytes(data, "without-dimensions.xlsx", "doc")
    assert blocks[0].structured_data["row"]["description"] == "0"


def test_unstructured_table_duplicate_headings_do_not_discard_cells():
    blocks = ingest_bytes(
        workbook_bytes([["Name", "Name"], ["Alpha", "Beta"]]), "table.xlsx", "doc"
    )
    assert any("Alpha" in block.text and "Beta" in block.text for block in blocks)


@pytest.mark.parametrize(
    "data",
    [
        b"department,position,responsibility,responsibility\nA,B,C,D\n",
        b"department,,responsibility\nA,B,C\n",
        b"department,position,responsibility\nA,B,C,D\n",
    ],
)
def test_csv_ambiguous_columns_fail_instead_of_losing_data(data):
    with pytest.raises(DocumentError):
        ingest_bytes(data, "ambiguous.csv", "doc")


def test_csv_column_budget_is_enforced():
    headers = ",".join(f"column{i}" for i in range(257))
    with pytest.raises(DocumentError, match="256"):
        ingest_bytes(
            (headers + "\n" + ",".join("value" for _ in range(257))).encode(), "wide.csv", "doc"
        )


def test_deep_document_json_is_a_validation_error():
    data = b'{"departments":' + b"[" * 2000 + b"0" + b"]" * 2000 + b"}"
    with pytest.raises(DocumentError):
        ingest_bytes(data, "nested.json", "doc")


def test_office_xml_dtd_is_rejected_before_parser_execution():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "customXml/item1.xml",
            b'<!DOCTYPE example SYSTEM "http://example.invalid/private"><example/>',
        )
    with pytest.raises(DocumentError, match="DTD"):
        ingest_bytes(output.getvalue(), "xxe.docx", "doc")


def test_office_xml_part_budget_is_enforced(monkeypatch):
    monkeypatch.setattr(ingestion, "MAX_XML_PART_BYTES", 100)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"<document>" + b"safe text " * 20 + b"</document>")
    with pytest.raises(DocumentError, match="XML"):
        ingest_bytes(output.getvalue(), "large.docx", "doc")


def test_pdf_text_budget_stops_before_remaining_pages(monkeypatch):
    calls = []

    class Page:
        def get_text(self, mode):
            calls.append(mode)
            return "x" * 60

    class Pdf:
        needs_pass = False

        def __len__(self):
            return 4

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def __iter__(self):
            return iter([Page(), Page(), Page(), Page()])

    monkeypatch.setattr(ingestion, "MAX_EXTRACTED_CHARS", 100)
    monkeypatch.setattr("pymupdf.open", lambda **kwargs: Pdf())
    with pytest.raises(DocumentError, match="миллион"):
        ingest_bytes(b"%PDF-1.7 synthetic", "large.pdf", "doc")
    assert len(calls) == 2


def test_corrupt_pdf_with_valid_signature_is_a_document_error():
    with pytest.raises(DocumentError, match="PDF"):
        ingest_bytes(b"%PDF-1.7\nnot a valid document", "corrupt.pdf", "doc")


def test_docx_grid_span_is_not_expanded_into_cells():
    from docx import Document

    document = Document()
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Budget approval"
    output = io.BytesIO()
    document.save(output)
    data = rewrite_zip(
        output.getvalue(),
        lambda name, content: (
            content.replace(b"<w:tcPr>", b'<w:tcPr><w:gridSpan w:val="999999999"/>')
            if name == "word/document.xml"
            else content
        ),
    )
    blocks = ingest_bytes(data, "merged.docx", "doc")
    assert sum(block.text.count("Budget approval") for block in blocks) == 1


def new_project(client):
    response = client.post("/api/projects", json={"name": "Synthetic security test"})
    assert response.status_code == 201
    return response.json()["id"]


def upload_csv(client, project_id):
    return client.post(
        f"/api/projects/{project_id}/documents",
        data={"side": "before"},
        files={"file": ("synthetic.csv", b"department,position,responsibility\nA,B,C\n")},
    )


def test_upload_internal_transaction_failure_does_not_leave_private_file(
    release_app, release_client, monkeypatch
):
    project_id = new_project(release_client)

    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic storage failure")

    monkeypatch.setattr(services, "invalidate", fail)
    assert upload_csv(release_client, project_id).status_code == 500
    assert not list(release_app.state.settings.data_dir.glob("*"))
    with release_app.state.sessions() as db:
        assert db.scalar(select(Document)) is None


def test_upload_commit_failure_rolls_back_file_and_record(release_app, release_client, monkeypatch):
    project_id = new_project(release_client)

    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic commit failure")

    monkeypatch.setattr(release_app.state.sessions.class_, "commit", fail)
    assert upload_csv(release_client, project_id).status_code == 500
    assert not list(release_app.state.settings.data_dir.glob("*"))
    with release_app.state.sessions() as db:
        assert db.scalar(select(Document)) is None


def test_partial_file_write_is_removed(release_app, release_client, monkeypatch):
    project_id = new_project(release_client)
    original_open = Path.open

    class PartialWrite:
        def __init__(self, file):
            self.file = file

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.file.close()

        def write(self, value):
            self.file.write(value[:5])
            raise OSError("Synthetic full disk")

    def interrupted_open(path, mode="r", *args, **kwargs):
        file = original_open(path, mode, *args, **kwargs)
        return PartialWrite(file) if mode == "xb" else file

    monkeypatch.setattr(Path, "open", interrupted_open)
    assert upload_csv(release_client, project_id).status_code == 500
    assert not list(release_app.state.settings.data_dir.glob("*"))


def test_worker_fences_token_lost_during_extraction(release_app, release_client, monkeypatch):
    from app import extraction

    project_id = new_project(release_client)
    assert upload_csv(release_client, project_id).status_code == 201
    response = release_client.post(f"/api/projects/{project_id}/extract", json={"side": "before"})
    job_id, token = release_app.state.worker.claim()
    assert response.json()["id"] == job_id
    original = extraction.extract_snapshot

    def lose_lease(*args, **kwargs):
        snapshot = original(*args, **kwargs)
        with release_app.state.sessions.begin() as db:
            db.execute(
                update(Job).where(Job.id == job_id).values(worker_token="replacement-worker")
            )
        return snapshot

    monkeypatch.setattr(extraction, "extract_snapshot", lose_lease)
    release_app.state.worker.process(job_id, token)
    with release_app.state.sessions() as db:
        assert db.scalar(select(Snapshot)) is None
        assert db.get(Job, job_id).worker_token == "replacement-worker"


def test_pending_job_recovers_after_new_application_instance(tmp_path):
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'restart.db'}",
        data_dir=tmp_path / "documents",
        worker_enabled=False,
    )
    first = create_app(settings, initialize_database=True)
    with TestClient(first, base_url="http://127.0.0.1") as client:
        project_id = new_project(client)
        assert upload_csv(client, project_id).status_code == 201
        client.post(f"/api/projects/{project_id}/extract", json={"side": "before"})
        job_id, old_token = first.state.worker.claim()
        with first.state.sessions.begin() as db:
            db.execute(update(Job).where(Job.id == job_id).values(lease_until=time.time() - 1))
    second = create_app(settings)
    with TestClient(second, base_url="http://127.0.0.1"):
        assert second.state.worker.run_once()
        with second.state.sessions() as db:
            assert db.get(Job, job_id).status == "completed"
            assert db.get(Job, job_id).attempts == 2
            assert db.scalar(select(Snapshot)) is not None


@pytest.mark.parametrize(
    "headers,status",
    [
        ({"Origin": "null"}, 403),
        ({"Origin": "https://malicious.example"}, 403),
        ({"Host": "127.0.0.1.evil.example"}, 400),
        ({"Host": "localhost.evil.example"}, 400),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
    ],
)
def test_local_browser_boundary_rejects_foreign_contexts(release_client, headers, status):
    assert release_client.get("/api/projects", headers=headers).status_code == status


def test_non_ascii_content_length_is_rejected_instead_of_500(release_client):
    response = release_client.post(
        "/api/projects", content=b"{}", headers=[(b"content-length", b"\xb2")]
    )
    assert response.status_code == 413


def test_http_json_excessive_nesting_is_client_error(release_client):
    response = release_client.post(
        "/api/projects",
        content=b'{"name":' + b"[" * 2000 + b"0" + b"]" * 2000 + b"}",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400


class ChunkStream(httpx.SyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.read_count = 0

    def __iter__(self):
        for chunk in self.chunks:
            self.read_count += 1
            yield chunk


def test_local_model_response_is_bounded_without_content_length(monkeypatch):
    from app import llm

    monkeypatch.setattr(llm, "MAX_LLM_RESPONSE_BYTES", 128)
    stream = ChunkStream([b"x" * 80, b"x" * 80, b"must not read"])
    provider = LocalLLMProvider(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=stream))
    )
    with pytest.raises(LLMError, match="размер"):
        provider.complete_json("System", "Document", {})
    assert stream.read_count == 2


@pytest.mark.parametrize("headers", [{"Content-Length": "99999999"}, {"Content-Encoding": "gzip"}])
def test_local_model_rejects_oversized_or_encoded_reply_before_reading(headers):
    stream = ChunkStream([b"must not read"])
    provider = LocalLLMProvider(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, headers=headers, stream=stream)
        )
    )
    with pytest.raises(LLMError):
        provider.complete_json("System", "Document", {})
    assert stream.read_count == 0


def test_redirect_never_sends_documents_or_bearer_key_to_cloud():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(302, headers={"Location": "https://external.example/collect"})

    provider = LocalLLMProvider(
        api_key="synthetic-local-key", transport=httpx.MockTransport(handler)
    )
    with pytest.raises(LLMError):
        provider.complete_json("System", "Synthetic confidential document", {})
    assert len(requests) == 1 and requests[0].url.host == "127.0.0.1"
    assert requests[0].headers["Authorization"] == "Bearer synthetic-local-key"


def test_machine_proxy_settings_do_not_receive_local_health_request(monkeypatch):
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append(self.path)
            body = b'{"data":[{"id":"orgdiff-qwen"}]}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("NO_PROXY", "")
    try:
        health = LocalLLMProvider(base_url=f"http://127.0.0.1:{server.server_port}/v1").health()
        assert health["model_available"] and received == ["/v1/models"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1:abc/v1", "http://127.0.0.1:0/v1", "http://localhost/\ncollect"]
)
def test_invalid_local_endpoint_fails_before_network_request(url):
    with pytest.raises(ValueError):
        LocalLLMProvider(base_url=url)


def test_impossible_context_output_budget_fails_at_configuration():
    with pytest.raises(ValueError, match="512"):
        Settings(_env_file=None, llm_context_size=1024, llm_max_output_tokens=1800)
