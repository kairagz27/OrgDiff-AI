"""Bounded document readers. No code, macros, OCR, or external services run here."""

import csv
import io
import json
import re
import zipfile
from pathlib import PurePosixPath
from typing import Any

from app.schemas import SourceBlock

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 1_000_000
MAX_ZIP_BYTES = 60 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".json"}


class DocumentError(ValueError):
    """A user-correctable document format or resource limit error."""


def validate_filename(filename: str) -> str:
    if not filename or "/" in filename or "\\" in filename or ":" in filename:
        raise DocumentError("Имя файла не должно содержать путь.")
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("Поддерживаются только PDF, DOCX, XLSX, CSV и JSON.")
    return extension


def _safe_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > 5000 or sum(i.file_size for i in infos) > MAX_ZIP_BYTES:
                raise DocumentError("Архив документа превышает допустимый размер.")
            for item in infos:
                path = PurePosixPath(item.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in item.filename:
                    raise DocumentError("Небезопасные пути внутри документа.")
                if "vbaproject" in item.filename.casefold():
                    raise DocumentError("Документы с макросами не поддерживаются.")
                if item.file_size > 1024 * 1024 and item.compress_size == 0:
                    raise DocumentError("Недопустимый сжатый документ.")
                if item.compress_size and item.file_size / item.compress_size > 200:
                    raise DocumentError("Подозрительный коэффициент сжатия документа.")
    except zipfile.BadZipFile as exc:
        raise DocumentError("Файл не является корректным документом Office.") from exc


def ingest_bytes(data: bytes, filename: str, document_id: str) -> list[SourceBlock]:
    extension = validate_filename(filename)
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise DocumentError("Файл пуст или превышает 20 МБ.")
    sections: list[tuple[str, str, dict[str, Any] | None]] = []
    try:
        if extension == ".pdf":
            import pymupdf

            if not data.startswith(b"%PDF-"):
                raise DocumentError("Содержимое файла не соответствует PDF.")
            with pymupdf.open(stream=data, filetype="pdf") as document:
                if document.needs_pass or len(document) > 500:
                    raise DocumentError("PDF зашифрован или содержит более 500 страниц.")
                for index, page in enumerate(document):
                    text = page.get_text("text").strip()
                    if text:
                        sections.append((f"Страница {index + 1}", text, None))
                if not sections:
                    raise DocumentError(
                        "В PDF нет текстового слоя. Для скана требуется OCR; OCR не установлен."
                    )
        elif extension in {".docx", ".xlsx"}:
            _safe_archive(data)
            if extension == ".docx":
                from docx import Document

                document = Document(io.BytesIO(data))
                # Block order keeps headings adjacent to the responsibilities they qualify.
                from docx.oxml.ns import qn
                from docx.table import Table
                from docx.text.paragraph import Paragraph

                paragraphs: list[tuple[int, str, int]] = []
                for index, element in enumerate(document.element.body):
                    text = ""
                    level = -1
                    if element.tag == qn("w:p"):
                        paragraph = Paragraph(element, document)
                        text = paragraph.text.strip()
                        heading = re.fullmatch(r"Heading (\d+)", paragraph.style.name)
                        if heading:
                            level = int(heading[1])
                    elif element.tag == qn("w:tbl"):
                        table = Table(element, document)
                        text = "\n".join(
                            " | ".join(cell.text for cell in row.cells) for row in table.rows
                        )
                    if text:
                        paragraphs.append((index + 1, text, level))
                if any(level == 2 for _, _, level in paragraphs):
                    # Real Word heading metadata supplies context without asking an LLM
                    # to infer department boundaries across unrelated role sections.
                    department_context: list[str] = []
                    role_lines: list[str] = []
                    role_start = 0
                    heading_context: dict[str, str] = {}
                    for index, text, level in paragraphs:
                        if level in {1, 2} and role_lines:
                            sections.append(
                                (
                                    f"Раздел роли, блоки {role_start}–{index - 1}",
                                    "\n\n".join(role_lines),
                                    {"heading_context": heading_context},
                                )
                            )
                            role_lines = []
                        if level == 1:
                            department_context = [text]
                        elif level == 2:
                            role_start = index
                            role_lines = [*department_context, text]
                            heading_context = {
                                "department": department_context[0] if department_context else "",
                                "position": text,
                            }
                        elif role_lines:
                            role_lines.append(text)
                        elif department_context:
                            department_context.append(text)
                    if role_lines:
                        sections.append(
                            (
                                f"Раздел роли, начиная с блока {role_start}",
                                "\n\n".join(role_lines),
                                {"heading_context": heading_context},
                            )
                        )
                elif paragraphs:
                    sections = [
                        (
                            "Текст документа (абзацы и таблицы по порядку)",
                            "\n\n".join(text for _, text, _ in paragraphs),
                            None,
                        )
                    ]
            else:
                from openpyxl import load_workbook

                workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
                try:
                    for sheet in workbook:
                        if sheet.max_row and sheet.max_row > 20000:
                            raise DocumentError("Лист содержит более 20 000 строк.")
                        rows = sheet.iter_rows(values_only=True)
                        header = next(rows, ())
                        names = [str(value or "").strip().lower() for value in header]
                        structured = {"department", "position", "responsibility"}.issubset(names)
                        if not structured and any(v is not None for v in header):
                            sections.append(
                                (
                                    f"Лист {sheet.title}, строка 1",
                                    " | ".join(str(v or "") for v in header),
                                    None,
                                )
                            )
                        for row_index, row in enumerate(rows, 2):
                            if row_index > 20000:
                                raise DocumentError("Лист содержит более 20 000 строк.")
                            if not any(v is not None for v in row):
                                continue
                            fields = dict(zip(names, [str(v or "") for v in row], strict=False))
                            text = "\n".join(f"{k}: {v}" for k, v in fields.items())
                            sections.append(
                                (
                                    f"Лист {sheet.title}, строка {row_index}",
                                    text,
                                    {"row": fields} if structured else None,
                                )
                            )
                finally:
                    workbook.close()
        elif extension == ".csv":
            text = data.decode("utf-8-sig")
            sample = text[:8192]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            reader = csv.DictReader(io.StringIO(text), dialect=dialect)
            names = [str(name).strip().lower() for name in (reader.fieldnames or [])]
            structured = {"department", "position", "responsibility"}.issubset(names)
            for index, row in enumerate(reader, 2):
                if index > 20000:
                    raise DocumentError("CSV содержит более 20 000 строк.")
                fields = {str(k).strip().lower(): str(v or "") for k, v in row.items() if k}
                sections.append(
                    (
                        f"Строка {index}",
                        "\n".join(f"{k}: {v}" for k, v in fields.items()),
                        {"row": fields} if structured else None,
                    )
                )
        else:
            payload = json.loads(data.decode("utf-8-sig"))
            if not isinstance(payload, dict):
                raise DocumentError("JSON должен быть объектом организационной структуры.")
            allowed = {
                "side",
                "departments",
                "positions",
                "responsibilities",
                "reporting_relationships",
                "coverage",
                "extraction_method",
                "warnings",
            }
            if set(payload) - allowed:
                raise DocumentError("JSON содержит неизвестные поля структуры.")
            for entity_type in (
                "departments",
                "positions",
                "responsibilities",
                "reporting_relationships",
            ):
                values = payload.get(entity_type, [])
                if not isinstance(values, list):
                    raise DocumentError("Списки сущностей JSON имеют неверный формат.")
                for index, entity in enumerate(values):
                    if not isinstance(entity, dict):
                        raise DocumentError("Каждая сущность JSON должна быть объектом.")
                    # Supplied references/coverage cannot assert authenticity or completeness.
                    entity = {k: v for k, v in entity.items() if k != "source_references"}
                    text = "\n".join(f"{k}: {v}" for k, v in entity.items())
                    sections.append(
                        (
                            f"{entity_type}[{index}]",
                            text,
                            {"entity_type": entity_type, "entity": entity},
                        )
                    )
        if not sections:
            raise DocumentError("Документ не содержит доступного текста или сущностей.")
        if sum(len(text) for _, text, _ in sections) > MAX_EXTRACTED_CHARS:
            raise DocumentError("Извлечённый текст превышает 1 миллион символов.")
        return [
            SourceBlock(
                id=f"{document_id}:{index}",
                document_id=document_id,
                document_name=filename,
                location=location,
                text=text,
                structured_data=structured,
            )
            for index, (location, text, structured) in enumerate(sections)
        ]
    except DocumentError:
        raise
    except (
        ValueError,
        UnicodeError,
        KeyError,
        OSError,
        TypeError,
        AttributeError,
        csv.Error,
    ) as exc:
        raise DocumentError(
            "Не удалось прочитать документ. Проверьте формат и содержимое."
        ) from exc
