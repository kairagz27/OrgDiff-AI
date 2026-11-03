"""Rebuild fictional input fixtures. This script never reads the answer key."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "demo"


def snapshot(side: str) -> dict:
    prefix = "b" if side == "before" else "a"
    departments = [
        {"id": f"{prefix}_exec", "name": "Дирекция", "description": "Управление компанией"},
        {
            "id": f"{prefix}_fin",
            "name": "Финансовый отдел",
            "parent_department_id": f"{prefix}_exec",
        },
        {
            "id": f"{prefix}_ops",
            "name": "Операционный отдел",
            "parent_department_id": f"{prefix}_exec",
        },
        {
            "id": f"{prefix}_people",
            "name": "Команда персонала",
            "parent_department_id": f"{prefix}_exec",
        },
    ]
    if side == "before":
        departments.append(
            {"id": "b_archive", "name": "Архивная служба", "parent_department_id": "b_exec"}
        )
    else:
        departments.append(
            {"id": "a_data", "name": "Отдел данных", "parent_department_id": "a_exec"}
        )

    role_specs = [
        ("director", "Генеральный директор", "exec"),
        ("fin", "Финансовый аналитик", "fin"),
        ("proc", "Специалист по закупкам" if side == "before" else "Координатор закупок", "ops"),
        ("support", "Менеджер клиентского сервиса", "ops"),
        ("hr", "Специалист по персоналу", "people"),
    ]
    role_specs.append(
        ("archive", "Архивариус", "archive")
        if side == "before"
        else ("data", "Аналитик данных", "data")
    )
    positions = [
        {
            "id": f"{prefix}_{key}",
            "title": title,
            "department_id": f"{prefix}_{dept}",
            "reports_to_position_id": None if key == "director" else f"{prefix}_director",
            "responsibility_ids": [],
        }
        for key, title, dept in role_specs
    ]
    specs = (
        [
            (
                "report",
                "Подготовка управленческой отчётности",
                "Финансовый аналитик готовит ежемесячную управленческую отчётность.",
                ["fin"],
                "exclusive",
            ),
            (
                "proc",
                "Согласование закупок",
                "Специалист по закупкам согласует закупки оборудования.",
                ["proc"],
                "exclusive",
            ),
            (
                "pay",
                "Расчёт заработной платы",
                "Финансовый аналитик рассчитывает заработную плату сотрудников.",
                ["fin"],
                "exclusive",
            ),
            (
                "support",
                "Обработка обращений клиентов",
                "Менеджер клиентского сервиса единолично принимает окончательные решения по обращениям клиентов.",
                ["support"],
                "exclusive",
            ),
            (
                "train",
                "Адаптация новых сотрудников",
                "Специалист по персоналу организует адаптацию новых сотрудников.",
                ["hr"],
                "exclusive",
            ),
            (
                "incident",
                "Координация инцидентов",
                "Менеджер клиентского сервиса совместно с финансовым аналитиком координирует инциденты.",
                ["support", "fin"],
                "shared",
            ),
            (
                "archive",
                "Архивирование бумажных актов",
                "Архивариус хранит оригиналы бумажных актов и ведёт журнал передачи.",
                ["archive"],
                "exclusive",
            ),
        ]
        if side == "before"
        else [
            (
                "report",
                "Подготовка управленческой отчётности",
                "Аналитик данных готовит ежемесячную управленческую отчётность.",
                ["data"],
                "exclusive",
            ),
            (
                "proc",
                "Согласование закупок",
                "Координатор закупок согласует закупки оборудования.",
                ["proc"],
                "exclusive",
            ),
            (
                "pay",
                "Расчет заработной платы сотрудников",
                "Финансовый аналитик рассчитывает заработную плату сотрудников.",
                ["fin"],
                "exclusive",
            ),
            (
                "support",
                "Обработка обращений клиентов",
                "Менеджер клиентского сервиса единолично принимает окончательные решения по обращениям клиентов.",
                ["support"],
                "exclusive",
            ),
            (
                "support_dup",
                "Обработка обращений клиентов",
                "Аналитик данных единолично принимает окончательные решения по обращениям клиентов.",
                ["data"],
                "exclusive",
            ),
            (
                "train",
                "Адаптация новых сотрудников",
                "Специалист по персоналу организует адаптацию новых сотрудников.",
                ["hr"],
                "exclusive",
            ),
            (
                "incident",
                "Координация инцидентов",
                "Менеджер клиентского сервиса совместно с финансовым аналитиком координирует инциденты.",
                ["support", "fin"],
                "shared",
            ),
            (
                "quality",
                "Контроль качества данных",
                "Аналитик данных проверяет полноту и корректность данных в реестрах.",
                ["data"],
                "exclusive",
            ),
        ]
    )
    responsibilities = []
    for key, title, description, owners, ownership in specs:
        responsibility_id = f"{prefix}_{key}"
        responsibilities.append(
            {
                "id": responsibility_id,
                "title": title,
                "description": description,
                "assigned_position_ids": [f"{prefix}_{owner}" for owner in owners],
                "ownership": ownership,
            }
        )
        for position in positions:
            if position["id"] in responsibilities[-1]["assigned_position_ids"]:
                position["responsibility_ids"].append(responsibility_id)
    return {
        "side": side,
        "coverage": "partial",
        "departments": departments,
        "positions": positions,
        "responsibilities": responsibilities,
        "reporting_relationships": [
            {
                "id": f"{prefix}_rel_{i}",
                "from_position_id": p["id"],
                "to_position_id": f"{prefix}_director",
            }
            for i, p in enumerate(positions)
            if p["reports_to_position_id"]
        ],
    }


def write_fixtures() -> None:
    from docx import Document
    from docx.shared import Inches, Pt
    from openpyxl import Workbook

    DEST.mkdir(exist_ok=True)
    for side in ("before", "after"):
        data = snapshot(side)
        (DEST / f"sever_{side}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        departments = {d["id"]: d for d in data["departments"]}
        positions = {p["id"]: p for p in data["positions"]}
        headers = [
            "department",
            "position",
            "responsibility",
            "description",
            "parent_department",
            "reports_to",
            "ownership",
        ]
        rows = []
        # Preserve a heading-only executive role and its parent links in tabular formats.
        for role in positions.values():
            if not role["responsibility_ids"]:
                dept = departments[role["department_id"]]
                parent = departments.get(dept.get("parent_department_id"), {})
                boss = positions.get(role.get("reports_to_position_id"), {})
                rows.append(
                    [
                        dept["name"],
                        role["title"],
                        "",
                        "",
                        parent.get("name", ""),
                        boss.get("title", ""),
                        "unspecified",
                    ]
                )
        for responsibility in data["responsibilities"]:
            for owner in responsibility["assigned_position_ids"]:
                role = positions[owner]
                dept = departments[role["department_id"]]
                parent = departments.get(dept.get("parent_department_id"), {})
                boss = positions.get(role.get("reports_to_position_id"), {})
                rows.append(
                    [
                        dept["name"],
                        role["title"],
                        responsibility["title"],
                        responsibility["description"],
                        parent.get("name", ""),
                        boss.get("title", ""),
                        responsibility["ownership"],
                    ]
                )
        with (DEST / f"sever_{side}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(rows)

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Структура"
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = "A2"
        sheet.column_dimensions["A"].width = 25
        sheet.column_dimensions["B"].width = 32
        sheet.column_dimensions["C"].width = 42
        sheet.column_dimensions["D"].width = 85
        workbook.save(DEST / f"sever_{side}.xlsx")

        document = Document()
        document.core_properties.title = (
            f"Север Лаб — {'до' if side == 'before' else 'после'} реорганизации"
        )
        document.core_properties.author = "OrgDiff synthetic fixtures"
        document.sections[0].top_margin = Inches(0.65)
        document.styles["Normal"].font.name = "Arial"
        document.styles["Normal"].font.size = Pt(10)
        document.add_heading(document.core_properties.title, 0)
        document.add_paragraph(
            "Полностью вымышленная компания. Учебные документы; персональных данных нет."
        )
        document.add_paragraph(
            "Это выборка положений о подразделениях. Полнота структуры не подтверждена; отсутствие функции в этом документе не доказывает её отмену."
        )
        for dept in data["departments"]:
            document.add_heading(dept["name"], 1)
            parent = departments.get(dept.get("parent_department_id"), {})
            if parent:
                document.add_paragraph(f"Подчиняется: {parent['name']}.")
            for position in data["positions"]:
                if position["department_id"] != dept["id"]:
                    continue
                document.add_heading(position["title"], 2)
                for responsibility in data["responsibilities"]:
                    if position["id"] in responsibility["assigned_position_ids"]:
                        document.add_paragraph(
                            f"{responsibility['title']}. {responsibility['description']}",
                            style="List Bullet",
                        )
        document.save(DEST / f"sever_{side}.docx")

    smoke = Document()
    smoke.add_heading("Вымышленная компания Север Лаб", 0)
    smoke.add_paragraph("Подразделение: Финансовый отдел. Должность: Финансовый аналитик.")
    smoke.add_paragraph("Финансовый аналитик готовит ежемесячную управленческую отчётность.")
    smoke.save(DEST / "qwen_smoke.docx")
    print(f"Generated 9 fictional fixtures in {DEST}")


if __name__ == "__main__":
    write_fixtures()
