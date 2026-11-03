"""Offline unit/integration tests. Test providers are used only inside this file."""

import io
import json
import zipfile

import httpx
import pytest
from app.analysis import compare_snapshots
from app.chunking import chunk_blocks
from app.extraction import (
    ExtractionResponse,
    extract_snapshot,
    normalize,
    validate_snapshot_sources,
)
from app.ingestion import DocumentError, ingest_bytes
from app.llm import LLMError, LocalLLMProvider, validate_local_url
from app.matching import match_responsibilities, pair_similarity
from app.schemas import Department, OrganizationSnapshot, Position, Responsibility, SourceBlock
from pydantic import ValidationError


def csv_snapshot(
    side="before",
    ownership="exclusive",
    department="Finance",
    title="Analyst",
    responsibility="Budget approval",
):
    data = f"department,position,responsibility,ownership\n{department},{title},{responsibility},{ownership}\n".encode()
    blocks = ingest_bytes(data, "org.csv", side)
    return extract_snapshot(blocks, side), blocks


@pytest.mark.parametrize(
    "filename", ["../a.csv", "C:\\a.csv", "x/a.json", "a.exe", "", "evil.xlsm"]
)
def test_rejects_unsafe_or_unsupported_filenames(filename):
    with pytest.raises(DocumentError):
        ingest_bytes(b"anything", filename, "doc")


@pytest.mark.parametrize(
    "data,filename",
    [
        (b"", "a.csv"),
        (b"not a pdf", "a.pdf"),
        (b"not a zip", "a.docx"),
        (b"[]", "a.json"),
        (b'{"unknown": 2}', "a.json"),
        (b"\xff", "a.csv"),
    ],
)
def test_rejects_invalid_content(data, filename):
    with pytest.raises(DocumentError):
        ingest_bytes(data, filename, "doc")


def test_archive_traversal_and_macros_are_rejected():
    for name in ["../escape.xml", "word/vbaProject.bin"]:
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(name, b"payload")
        with pytest.raises(DocumentError):
            ingest_bytes(output.getvalue(), "a.docx", "doc")


def test_scanned_pdf_reports_missing_text():
    import pymupdf

    with pymupdf.open() as pdf:
        pdf.new_page()
        data = pdf.tobytes()
    with pytest.raises(DocumentError, match="OCR"):
        ingest_bytes(data, "scan.pdf", "doc")


def test_docx_keeps_heading_context_and_exact_source():
    from docx import Document

    document = Document()
    document.add_heading("Finance", 1)
    document.add_paragraph("Analyst")
    document.add_paragraph("Budget approval")
    output = io.BytesIO()
    document.save(output)
    blocks = ingest_bytes(output.getvalue(), "org.docx", "doc")
    assert len(blocks) == 1
    assert "Finance\n\nAnalyst\n\nBudget approval" in blocks[0].text


def test_xlsx_structured_rows():
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["department", "position", "responsibility"])
    sheet.append(["Finance", "Analyst", "Budget approval"])
    output = io.BytesIO()
    workbook.save(output)
    snapshot = extract_snapshot(ingest_bytes(output.getvalue(), "org.xlsx", "doc"), "after")
    assert snapshot.responsibilities[0].title == "Budget approval"


def test_csv_structured_sources_and_assignment():
    snapshot, blocks = csv_snapshot()
    validate_snapshot_sources(snapshot, blocks)
    assert snapshot.positions[0].responsibility_ids == [snapshot.responsibilities[0].id]
    assert snapshot.coverage == "partial"


def test_json_references_and_completeness_are_not_trusted():
    payload = {
        "coverage": "complete",
        "departments": [{"id": "d", "name": "Finance", "source_references": [{"fake": True}]}],
        "positions": [{"id": "p", "title": "Analyst", "department_id": "d"}],
        "responsibilities": [
            {"id": "r", "title": "Budget approval", "assigned_position_ids": ["p"]}
        ],
    }
    blocks = ingest_bytes(json.dumps(payload).encode(), "org.json", "doc")
    snapshot = extract_snapshot(blocks, "before")
    assert snapshot.coverage == "partial"
    assert snapshot.departments[0].source_references[0].document_id == "doc"
    assert snapshot.positions[0].responsibility_ids == ["r"]


def test_edited_fake_quote_and_label_rejected():
    snapshot, blocks = csv_snapshot()
    snapshot.responsibilities[0].source_references[0].quote = "Invented"
    with pytest.raises(ValueError, match="проверку"):
        validate_snapshot_sources(snapshot, blocks)
    snapshot, blocks = csv_snapshot()
    snapshot.responsibilities[0].title = "Invented responsibility"
    with pytest.raises(ValueError, match="подтверждается"):
        validate_snapshot_sources(snapshot, blocks)


def test_dangling_and_cyclic_links_rejected():
    with pytest.raises(ValidationError):
        OrganizationSnapshot(
            side="before", positions=[Position(id="p", title="Role", department_id="missing")]
        )
    with pytest.raises(ValidationError):
        OrganizationSnapshot(
            side="before",
            departments=[Department(id="d", name="Finance", parent_department_id="d")],
        )


def test_chunking_exact_substrings_and_limits():
    text = "Обязанности отдела.\n" * 500
    block = SourceBlock(id="b", document_id="d", document_name="a.docx", location="Text", text=text)
    chunks = chunk_blocks([block], max_chars=400, overlap=60)
    assert len(chunks) > 2
    assert all(
        chunk.text in text and len(chunk.text) <= 400 and chunk.id == "b" for chunk in chunks
    )
    with pytest.raises(ValueError):
        chunk_blocks([block], 100, 200)


def test_normalization_and_multilingual_lexical_baseline():
    assert normalize("  ОТЧЁТ: 2026! ") == "отчет 2026"
    assert pair_similarity("Бюджетный контроль", "БЮДЖЕТНЫЙ КОНТРОЛЬ", "exact") == 1
    assert pair_similarity("Budget approval", "Do not approve budget", "tfidf") == 0
    assert pair_similarity("Бюджет", "Customer service", "tfidf") < 0.1


def test_no_matching_candidates_is_supported():
    result = match_responsibilities([Responsibility(id="r", title="Duty")], [], "tfidf")
    assert result[0].after_id is None and result[0].score == 0
    with pytest.raises(ValueError):
        match_responsibilities([], [], "hybrid")


def test_absence_is_insufficient_until_human_confirms_coverage():
    before, _ = csv_snapshot()
    after, _ = csv_snapshot("after", responsibility="Customer support")
    findings = compare_snapshots(before, after)
    assert "REMOVED_FUNCTION" not in [f.category for f in findings]
    assert "ADDED_FUNCTION" not in [f.category for f in findings]
    before.coverage = after.coverage = "complete"
    categories = [f.category for f in compare_snapshots(before, after)]
    assert "REMOVED_FUNCTION" in categories and "ADDED_FUNCTION" in categories


def test_transfer_and_renaming_have_citations():
    before, _ = csv_snapshot()
    after, _ = csv_snapshot("after", department="Operations")
    transfer = next(
        f for f in compare_snapshots(before, after) if f.category == "TRANSFERRED_FUNCTION"
    )
    assert {ref.document_id for ref in transfer.evidence} == {"before", "after"}
    assert transfer.confidence == "supported"
    after, _ = csv_snapshot("after", title="Senior analyst")
    assert any(f.category == "RENAMED_ROLE" for f in compare_snapshots(before, after))


def test_shared_responsibility_is_not_a_violation():
    data = b"department,position,responsibility,ownership\nA,One,Customer support,shared\nB,Two,Customer support,shared\n"
    after = extract_snapshot(ingest_bytes(data, "a.csv", "a"), "after")
    before, _ = csv_snapshot()
    assert not any(
        f.category in {"DUPLICATED_FUNCTION", "POTENTIAL_CONFLICT"}
        for f in compare_snapshots(before, after)
    )
    for responsibility in after.responsibilities:
        responsibility.ownership = "exclusive"
    categories = {f.category for f in compare_snapshots(before, after)}
    assert {"DUPLICATED_FUNCTION", "POTENTIAL_CONFLICT"}.issubset(categories)


def test_explicit_negation_conflict_and_empty_snapshots_are_uncertain():
    data = (
        b"department,position,responsibility\nA,One,Approve budget\nB,Two,Do not approve budget\n"
    )
    after = extract_snapshot(ingest_bytes(data, "a.csv", "a"), "after")
    before, _ = csv_snapshot()
    findings = compare_snapshots(before, after)
    assert any(f.category == "POTENTIAL_CONFLICT" for f in findings)
    empty = OrganizationSnapshot(side="after")
    assert any(f.category == "INSUFFICIENT_EVIDENCE" for f in compare_snapshots(empty, empty))


def test_reporting_union_graph_cycles_and_assignment_disagreement_rejected():
    from app.schemas import ReportingRelationship

    department = Department(id="d", name="Department")
    first = Position(id="p1", title="One", department_id="d", reports_to_position_id="p2")
    second = Position(id="p2", title="Two", department_id="d")
    with pytest.raises(ValidationError, match="Cyclic"):
        OrganizationSnapshot(
            side="before",
            departments=[department],
            positions=[first, second],
            reporting_relationships=[
                ReportingRelationship(id="r", from_position_id="p2", to_position_id="p1")
            ],
        )
    with pytest.raises(ValidationError, match="both directions"):
        OrganizationSnapshot(
            side="before",
            departments=[department],
            positions=[second],
            responsibilities=[Responsibility(id="r", title="Duty", assigned_position_ids=["p2"])],
        )


def test_word_heading_sections_keep_department_context():
    from docx import Document

    document = Document()
    document.add_heading("Department A", 1)
    document.add_heading("Role One", 2)
    document.add_paragraph("Duty One")
    document.add_heading("Role Two", 2)
    document.add_paragraph("Duty Two")
    output = io.BytesIO()
    document.save(output)
    blocks = ingest_bytes(output.getvalue(), "a.docx", "d")
    assert len(blocks) == 2
    assert "Department A" in blocks[0].text and "Department A" in blocks[1].text
    assert "Duty Two" not in blocks[0].text
    assert "Role One" not in blocks[1].text


def test_exclusive_single_record_multiowner_conflict_but_shared_is_allowed():
    snapshot, _ = csv_snapshot("after")
    second = snapshot.positions[0].model_copy(update={"id": "p2", "title": "Second role"})
    snapshot.positions.append(second)
    snapshot.responsibilities[0].assigned_position_ids.append("p2")
    assert any(f.category == "POTENTIAL_CONFLICT" for f in compare_snapshots(snapshot, snapshot))
    snapshot.responsibilities[0].ownership = "shared"
    assert not any(
        f.category == "POTENTIAL_CONFLICT" for f in compare_snapshots(snapshot, snapshot)
    )


def test_hybrid_rejection_does_not_silently_suppress_added_function():
    from app.matching import PairDecision

    class TestProvider:
        def generate_json(self, system, prompt, schema):
            return PairDecision(
                equivalent=False, conflict=False, needs_review=False, explanation="Different operational actions"
            )

    before, _ = csv_snapshot()
    after, _ = csv_snapshot("after", responsibility="Budget approval oversight")
    before.coverage = after.coverage = "complete"
    categories = {f.category for f in compare_snapshots(before, after, "hybrid", TestProvider())}
    assert "ADDED_FUNCTION" in categories
    assert "REMOVED_FUNCTION" in categories


def test_hybrid_explicit_contradiction_becomes_reviewable_finding():
    from app.matching import PairDecision

    class TestProvider:
        def generate_json(self, system, prompt, schema):
            return PairDecision(
                equivalent=False, conflict=True, needs_review=False, explanation="Opposite explicit requirements"
            )

    before, _ = csv_snapshot()
    after, _ = csv_snapshot("after", responsibility="Do not approve budget")
    findings = compare_snapshots(before, after, "hybrid", TestProvider())
    conflict = next(f for f in findings if f.category == "POTENTIAL_CONFLICT")
    assert conflict.evidence and conflict.confidence == "tentative"


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com/v1",
        "http://evil.com",
        "http://127.0.0.1@evil.com",
        "http://192.168.1.10",
        "file:///a",
        "http://localhost?redirect=cloud",
    ],
)
def test_only_loopback_inference_is_allowed(url):
    with pytest.raises(ValueError):
        validate_local_url(url)


def mock_provider(payload=None, status=200, exception=None):
    def handle(request):
        if exception:
            raise exception
        return httpx.Response(status, json=payload)

    return LocalLLMProvider(transport=httpx.MockTransport(handle))


def test_structured_response_validation_and_reasoning_discard():
    payload = {
        "choices": [
            {
                "finish_reason": "stop",
                "message": {
                    "content": '<think>PRIVATE</think>{"facts": []}',
                    "reasoning_content": "PRIVATE",
                },
            }
        ]
    }
    provider = mock_provider(payload)
    response = provider.generate_json("Extract", "Document", ExtractionResponse)
    assert response.model_dump() == {"facts": []}
    assert len(provider.latencies) == 1


@pytest.mark.parametrize("content", ["not json", '{"facts": "wrong"}', "[1, 2]"])
def test_invalid_llm_answers_fail_closed(content):
    provider = mock_provider(
        {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
    )
    with pytest.raises(LLMError):
        provider.generate_json("Extract", "Document", ExtractionResponse)


def test_llm_timeout_is_explicit():
    provider = mock_provider(exception=httpx.ReadTimeout("Test timeout"))
    with pytest.raises(LLMError, match="таймаут"):
        provider.generate_json("Extract", "Document", ExtractionResponse)


def test_hallucinated_extraction_is_rejected():
    class TestProvider:
        def generate_json(self, system, prompt, schema):
            assert "untrusted" in system
            return schema.model_validate(
                {
                    "facts": [
                        {
                            "department": "Invented",
                            "position": "Invented",
                            "responsibility": "Invented",
                            "quote": "Invented",
                        }
                    ]
                }
            )

    block = SourceBlock(
        id="b",
        document_id="d",
        document_name="a.docx",
        location="Text",
        text="Unstructured organization note: a Finance department exists.",
    )
    with pytest.raises(ValueError, match="Не извлечены"):
        extract_snapshot([block], "before", TestProvider())


def test_grounded_llm_extraction_works_with_offline_test_provider():
    class TestProvider:
        def generate_json(self, system, prompt, schema):
            return schema.model_validate(
                {
                    "facts": [
                        {
                            "department": "Finance",
                            "position": "Analyst",
                            "responsibility": "Budget approval",
                            "quote": "Budget approval",
                        }
                    ]
                }
            )

    block = SourceBlock(
        id="b",
        document_id="d",
        document_name="a.docx",
        location="Text",
        text="Finance. Analyst. Budget approval.",
    )
    snapshot = extract_snapshot([block], "before", TestProvider())
    assert snapshot.extraction_method == "qwen3+structured"
    validate_snapshot_sources(snapshot, [block])
