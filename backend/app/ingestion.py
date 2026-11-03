"""Bounded document readers. No code, macros, OCR, or external services run here."""

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import PurePosixPath
from typing import Any

from app.schemas import SourceBlock

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 1_000_000
MAX_ZIP_BYTES = 60 * 1024 * 1024
MAX_XML_PART_BYTES = 8 * 1024 * 1024
MAX_XML_TOTAL_BYTES = 20 * 1024 * 1024
MAX_SOURCE_BLOCKS = 20_000
MAX_TABULAR_ROWS = 20_000
MAX_TABULAR_COLUMNS = 256
MAX_TABULAR_CELLS = 250_000
MAX_WORKSHEETS = 32
MAX_CELL_CHARS = 32_767
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".json"}


class DocumentError(ValueError):
    """A user-correctable document format or resource limit error."""


def validate_filename(filename: str) -> str:
    if (
        not filename
        or len(filename) > 240
        or "/" in filename
        or "\\" in filename
        or ":" in filename
        or any(ord(char) < 32 for char in filename)
    ):
        raise DocumentError("Имя файла не должно содержать путь.")
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("Поддерживаются только PDF, DOCX, XLSX, CSV и JSON.")
    return extension


def _coordinate(value: str) -> tuple[int, int]:
    matched = re.fullmatch(r"\$?([A-Za-z]{1,3})\$?([1-9][0-9]{0,5})", value)
    if not matched:
        raise DocumentError("Некорректная координата ячейки XLSX.")
    column = 0
    for character in matched[1].upper():
        column = column * 26 + ord(character) - ord("A") + 1
    row = int(matched[2])
    if column > MAX_TABULAR_COLUMNS or row > MAX_TABULAR_ROWS:
        raise DocumentError("XLSX превышает лимит 256 столбцов или 20 000 строк.")
    return column, row


def _safe_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > 5000 or sum(i.file_size for i in infos) > MAX_ZIP_BYTES:
                raise DocumentError("Архив документа превышает допустимый размер.")
            xml_bytes = xml_text_chars = cells = rows = rectangular_cells = sheets = 0
            names: set[str] = set()
            for item in infos:
                path = PurePosixPath(item.filename)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or "\\" in item.filename
                    or ":" in item.filename
                    or item.filename in names
                ):
                    raise DocumentError("Небезопасные пути внутри документа.")
                names.add(item.filename)
                if "vbaproject" in item.filename.casefold():
                    raise DocumentError("Документы с макросами не поддерживаются.")
                if item.file_size > 1024 * 1024 and item.compress_size == 0:
                    raise DocumentError("Недопустимый сжатый документ.")
                if item.compress_size and item.file_size / item.compress_size > 200:
                    raise DocumentError("Подозрительный коэффициент сжатия документа.")
                if item.flag_bits & 1:
                    raise DocumentError("Зашифрованные документы Office не поддерживаются.")
                if not item.filename.lower().endswith((".xml", ".rels")):
                    continue
                xml_bytes += item.file_size
                if item.file_size > MAX_XML_PART_BYTES or xml_bytes > MAX_XML_TOTAL_BYTES:
                    raise DocumentError("XML-часть документа превышает допустимый размер.")
                # Bound XML before python-docx/openpyxl construct their object graphs.
                xml_data = archive.read(item)
                declarations = xml_data.replace(b"\x00", b"").upper()
                if b"<!DOCTYPE" in declarations or b"<!ENTITY" in declarations:
                    raise DocumentError("DTD и объявления XML-сущностей не поддерживаются.")
                events = ET.iterparse(io.BytesIO(xml_data), events=("start", "end"))
                _, root_element = next(events)
                is_sheet = (
                    root_element.tag
                    == "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}worksheet"
                )
                if is_sheet:
                    sheets += 1
                    if sheets > MAX_WORKSHEETS:
                        raise DocumentError("XLSX содержит более 32 листов.")
                maximum_column = maximum_row = 0
                declared_bounds: tuple[int, int] | None = None
                for event, element in events:
                    if event != "end":
                        continue
                    xml_text_chars += sum(
                        len(value)
                        for value in (element.text, element.tail)
                        if value and value.strip()
                    )
                    if xml_text_chars > MAX_EXTRACTED_CHARS:
                        raise DocumentError("Текст XML документа превышает 1 миллион символов.")
                    tag = element.tag.rsplit("}", 1)[-1]
                    if not is_sheet:
                        element.clear()
                        continue
                    if tag == "dimension" and element.get("ref"):
                        declared_bounds = _coordinate(element.get("ref").split(":")[-1])
                    elif tag == "row":
                        if element.get("r"):
                            _, row_index = _coordinate("A" + element.get("r"))
                            maximum_row = max(maximum_row, row_index)
                    elif tag == "c":
                        cells += 1
                        if cells > MAX_TABULAR_CELLS:
                            raise DocumentError("XLSX превышает лимит 250 000 ячеек.")
                        if element.get("r"):
                            column, row_index = _coordinate(element.get("r"))
                            maximum_column = max(maximum_column, column)
                            maximum_row = max(maximum_row, row_index)
                    element.clear()
                if not is_sheet:
                    continue
                if declared_bounds:
                    if maximum_column > declared_bounds[0] or maximum_row > declared_bounds[1]:
                        raise DocumentError(
                            "Размеры листа XLSX не соответствуют его ячейкам. Пересохраните файл."
                        )
                    maximum_column = max(maximum_column, declared_bounds[0])
                    maximum_row = max(maximum_row, declared_bounds[1])
                rows += maximum_row
                rectangular_cells += maximum_column * maximum_row
                if rows > MAX_TABULAR_ROWS or rectangular_cells > MAX_TABULAR_CELLS:
                    raise DocumentError(
                        "Совокупные размеры листов XLSX превышают лимит 20 000 строк / 250 000 ячеек."
                    )
    except (zipfile.BadZipFile, ET.ParseError) as exc:
        raise DocumentError("Файл не является корректным документом Office.") from exc


def ingest_bytes(data: bytes, filename: str, document_id: str) -> list[SourceBlock]:
    extension = validate_filename(filename)
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise DocumentError("Файл пуст или превышает 20 МБ.")
    sections: list[tuple[str, str, dict[str, Any] | None]] = []
    extracted_chars = 0

    def add_section(location: str, text: str, structured: dict[str, Any] | None = None) -> None:
        nonlocal extracted_chars
        extracted_chars += len(text)
        if extracted_chars > MAX_EXTRACTED_CHARS or len(sections) >= MAX_SOURCE_BLOCKS:
            raise DocumentError(
                "Извлечённый текст превышает 1 миллион символов или 20 000 фрагментов."
            )
        sections.append((location, text, structured))

    def cell_text(value: Any) -> str:
        result = "" if value is None else str(value)
        if len(result) > MAX_CELL_CHARS:
            raise DocumentError("Ячейка таблицы превышает 32 767 символов.")
        return result

    try:
        if extension == ".pdf":
            import pymupdf

            if not data.startswith(b"%PDF-"):
                raise DocumentError("Содержимое файла не соответствует PDF.")
            try:
                parsed_pdf = pymupdf.open(stream=data, filetype="pdf")
            except pymupdf.FileDataError as exc:
                raise DocumentError("PDF повреждён или имеет некорректную структуру.") from exc
            with parsed_pdf as document:
                if document.needs_pass or len(document) > 500:
                    raise DocumentError("PDF зашифрован или содержит более 500 страниц.")
                for index, page in enumerate(document):
                    text = page.get_text("text").strip()
                    if text:
                        add_section(f"Страница {index + 1}", text)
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
                from docx.text.paragraph import Paragraph

                paragraphs: list[tuple[int, str, int]] = []
                paragraph_chars = 0
                for index, element in enumerate(document.element.body):
                    if index >= MAX_SOURCE_BLOCKS:
                        raise DocumentError("DOCX содержит более 20 000 блоков.")
                    text = ""
                    level = -1
                    if element.tag == qn("w:p"):
                        paragraph = Paragraph(element, document)
                        text = paragraph.text.strip()
                        heading = re.fullmatch(r"Heading (\d+)", paragraph.style.name)
                        if heading:
                            level = int(heading[1])
                    elif element.tag == qn("w:tbl"):
                        table_lines = []
                        table_chars = 0
                        # Read physical XML cells; Row.cells expands gridSpan and
                        # recursively follows vMerge chains controlled by the file.
                        for row in element.findall(qn("w:tr")):
                            cells = row.findall(qn("w:tc"))
                            if len(cells) > MAX_TABULAR_COLUMNS:
                                raise DocumentError("Таблица DOCX превышает 256 столбцов.")
                            line = " | ".join(
                                cell_text(
                                    "\n".join(
                                        "".join(
                                            node.text or "" for node in paragraph.iter(qn("w:t"))
                                        )
                                        for paragraph in cell.iter(qn("w:p"))
                                    )
                                )
                                for cell in cells
                            )
                            table_chars += len(line)
                            if table_chars + paragraph_chars > MAX_EXTRACTED_CHARS:
                                raise DocumentError("Текст DOCX превышает 1 миллион символов.")
                            table_lines.append(line)
                        text = "\n".join(table_lines)
                    if text:
                        paragraph_chars += len(text)
                        if paragraph_chars > MAX_EXTRACTED_CHARS:
                            raise DocumentError("Текст DOCX превышает 1 миллион символов.")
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
                            add_section(
                                f"Раздел роли, блоки {role_start}–{index - 1}",
                                "\n\n".join(role_lines),
                                {"heading_context": heading_context},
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
                        add_section(
                            f"Раздел роли, начиная с блока {role_start}",
                            "\n\n".join(role_lines),
                            {"heading_context": heading_context},
                        )
                elif paragraphs:
                    add_section(
                        "Текст документа (абзацы и таблицы по порядку)",
                        "\n\n".join(text for _, text, _ in paragraphs),
                    )
            else:
                from openpyxl import load_workbook

                workbook = load_workbook(
                    io.BytesIO(data), read_only=True, data_only=True, keep_links=False
                )
                try:
                    if len(workbook.worksheets) > MAX_WORKSHEETS:
                        raise DocumentError("XLSX содержит более 32 листов.")
                    row_count = 0
                    for sheet in workbook:
                        if sheet.max_row and sheet.max_row > MAX_TABULAR_ROWS:
                            raise DocumentError("Лист содержит более 20 000 строк.")
                        if sheet.max_column and sheet.max_column > MAX_TABULAR_COLUMNS:
                            raise DocumentError("Лист содержит более 256 столбцов.")
                        width = sheet.max_column or MAX_TABULAR_COLUMNS
                        # XML preflight verifies dimensions against real coordinates;
                        # reset prevents truncated input when dimensions are omitted.
                        sheet.reset_dimensions()
                        rows = sheet.iter_rows(max_col=width, values_only=True)
                        header = next(rows, ())
                        if not header:
                            continue
                        row_count += 1
                        names = [cell_text(value).strip().lower() for value in header]
                        while names and not names[-1]:
                            names.pop()
                        structured = {"department", "position", "responsibility"}.issubset(names)
                        if structured and len(names) != len(set(names)):
                            raise DocumentError(
                                "Заголовки структурированной таблицы должны быть уникальными."
                            )
                        if not structured and any(v is not None for v in header):
                            add_section(
                                f"Лист {sheet.title}, строка 1",
                                " | ".join(cell_text(v) for v in header[: len(names)]),
                            )
                        for row_index, row in enumerate(rows, 2):
                            row_count += 1
                            if row_count > MAX_TABULAR_ROWS:
                                raise DocumentError("XLSX содержит более 20 000 строк суммарно.")
                            if not any(v is not None for v in row):
                                continue
                            values = [cell_text(value) for value in row]
                            while values and not values[-1]:
                                values.pop()
                            if structured:
                                if len(values) > len(names):
                                    raise DocumentError(
                                        "В таблице есть данные без заголовков столбцов."
                                    )
                                fields = dict(
                                    zip(
                                        names,
                                        values + [""] * (len(names) - len(values)),
                                        strict=True,
                                    )
                                )
                                text = "\n".join(f"{k}: {v}" for k, v in fields.items())
                                add_section(
                                    f"Лист {sheet.title}, строка {row_index}", text, {"row": fields}
                                )
                            else:
                                add_section(
                                    f"Лист {sheet.title}, строка {row_index}", " | ".join(values)
                                )
                finally:
                    workbook.close()
        elif extension == ".csv":
            text = data.decode("utf-8-sig")
            if len(text) > MAX_EXTRACTED_CHARS:
                raise DocumentError("CSV превышает 1 миллион символов.")
            sample = text[:8192]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            reader = csv.DictReader(io.StringIO(text), dialect=dialect)
            names = [str(name).strip().lower() for name in (reader.fieldnames or [])]
            if len(names) > MAX_TABULAR_COLUMNS:
                raise DocumentError("CSV содержит более 256 столбцов.")
            if len(names) != len(set(names)) or any(not name for name in names):
                raise DocumentError("Заголовки CSV должны быть непустыми и уникальными.")
            structured = {"department", "position", "responsibility"}.issubset(names)
            for index, row in enumerate(reader, 2):
                if index > MAX_TABULAR_ROWS:
                    raise DocumentError("CSV содержит более 20 000 строк.")
                if None in row:
                    raise DocumentError("В строке CSV больше значений, чем заголовков.")
                fields = {str(k).strip().lower(): cell_text(v) for k, v in row.items()}
                add_section(
                    f"Строка {index}",
                    "\n".join(f"{k}: {v}" for k, v in fields.items()),
                    {"row": fields} if structured else None,
                )
        else:
            decoded = data.decode("utf-8-sig")
            if len(decoded) > MAX_EXTRACTED_CHARS:
                raise DocumentError("JSON превышает 1 миллион символов.")
            payload = json.loads(decoded)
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
                if len(values) > MAX_SOURCE_BLOCKS:
                    raise DocumentError("JSON содержит слишком много сущностей.")
                for index, entity in enumerate(values):
                    if not isinstance(entity, dict):
                        raise DocumentError("Каждая сущность JSON должна быть объектом.")
                    # Supplied references/coverage cannot assert authenticity or completeness.
                    entity = {k: v for k, v in entity.items() if k != "source_references"}
                    text = "\n".join(f"{k}: {v}" for k, v in entity.items())
                    add_section(
                        f"{entity_type}[{index}]",
                        text,
                        {"entity_type": entity_type, "entity": entity},
                    )
        if not sections:
            raise DocumentError("Документ не содержит доступного текста или сущностей.")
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
        RecursionError,
    ) as exc:
        raise DocumentError(
            "Не удалось прочитать документ. Проверьте формат и содержимое."
        ) from exc
