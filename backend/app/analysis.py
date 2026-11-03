"""Explainable organizational diff. Absence and uncertainty remain distinct."""

from collections import Counter
from collections.abc import Callable

from app.extraction import normalize
from app.llm import LLMProvider
from app.matching import (
    DUPLICATE_THRESHOLD,
    MATCH_THRESHOLD,
    match_responsibilities,
    negation_mismatch,
    similarity_matrix,
)
from app.schemas import Finding, OrganizationSnapshot, Responsibility, SourceReference
from app.schemas import FindingCategory as Category


def _refs(*entities: object) -> list[SourceReference]:
    result = []
    seen = set()
    for entity in entities:
        for ref in getattr(entity, "source_references", []):
            key = (ref.block_id, ref.quote)
            if key not in seen:
                seen.add(key)
                result.append(ref)
    return result


def _owners(snapshot: OrganizationSnapshot, responsibility: Responsibility) -> tuple[str, str]:
    positions = {p.id: p for p in snapshot.positions}
    departments = {d.id: d for d in snapshot.departments}
    owners, deps = [], []
    for position_id in responsibility.assigned_position_ids:
        position = positions.get(position_id)
        if not position:
            continue
        department = departments[position.department_id].name
        owners.append(f"{department} / {position.title}")
        deps.append(department)
    return "; ".join(owners) or "Владелец не указан", "; ".join(sorted(set(deps)))


def _owner_refs(
    snapshot: OrganizationSnapshot, responsibility: Responsibility
) -> list[SourceReference]:
    positions = {p.id: p for p in snapshot.positions}
    departments = {d.id: d for d in snapshot.departments}
    entities = [responsibility]
    for position_id in responsibility.assigned_position_ids:
        position = positions.get(position_id)
        if position:
            entities.extend([position, departments[position.department_id]])
    return _refs(*entities)


def _unique_refs(*groups: list[SourceReference]) -> list[SourceReference]:
    return list({(ref.block_id, ref.quote): ref for group in groups for ref in group}.values())


def compare_snapshots(
    before: OrganizationSnapshot,
    after: OrganizationSnapshot,
    method: str = "tfidf",
    provider: LLMProvider | None = None,
    progress: Callable[[str, int], None] | None = None,
) -> list[Finding]:
    matches = match_responsibilities(
        before.responsibilities,
        after.responsibilities,
        method=method,
        provider=provider,
        progress=progress,
    )
    old = {r.id: r for r in before.responsibilities}
    new = {r.id: r for r in after.responsibilities}
    findings: list[Finding] = []
    if not before.responsibilities or not after.responsibilities:
        findings.append(
            Finding(
                category=Category.INSUFFICIENT_EVIDENCE,
                title="Для сравнения недостаточно описаний функций",
                department="Все подразделения",
                explanation="Хотя бы в одной структуре не извлечены обязанности. Пустой набор не подтверждает отсутствие функций в организации.",
                evidence=[],
                confidence="insufficient",
                risk="high",
                matching_method=method,
                next_step="Добавьте описания обязанностей и проверьте результаты извлечения перед сравнением.",
            )
        )
    matched_new: set[str] = set()
    accepted = [m for m in matches if m.after_id and m.score >= MATCH_THRESHOLD]
    mapping = {m.before_id: m.after_id for m in accepted}

    for match in matches:
        previous = old[match.before_id]
        old_owner, old_department = _owners(before, previous)
        if match.conflict and match.after_id:
            conflicting = new[match.after_id]
            new_owner, new_department = _owners(after, conflicting)
            findings.append(
                Finding(
                    category=Category.POTENTIAL_CONFLICT,
                    title=f"Возможное противоречие требований: {previous.title}",
                    department=new_department,
                    before=old_owner,
                    after=new_owner,
                    explanation="Локальная модель обнаружила возможное противоречие между формулировками до и после. "
                    + match.explanation,
                    evidence=_unique_refs(
                        _owner_refs(before, previous), _owner_refs(after, conflicting)
                    ),
                    confidence="tentative",
                    risk="high",
                    matching_method=method,
                    before_responsibility_ids=[previous.id],
                    after_responsibility_ids=[conflicting.id],
                    next_step="Сверьте область действия и сроки требований; возможна намеренная смена регламента.",
                )
            )
        current = new.get(match.after_id) if match.score >= MATCH_THRESHOLD else None
        if current is None:
            complete = after.coverage == "complete" and not match.needs_review
            findings.append(
                Finding(
                    category=Category.REMOVED_FUNCTION
                    if complete
                    else Category.INSUFFICIENT_EVIDENCE,
                    title=f"Эквивалент функции не найден: {previous.title}",
                    department=old_department,
                    before=old_owner,
                    after="Эквивалент в документах после не найден",
                    explanation=(
                        "В наборе документов после, отмеченном человеком как полный, не найден подходящий эквивалент. Это кандидат на снятую функцию, требующий проверки владельцем."
                        if complete
                        else "В документах после не найден эквивалент. Полнота этих документов не подтверждена, поэтому исчезновение функции не доказано."
                    ),
                    evidence=_owner_refs(before, previous),
                    confidence="tentative" if complete else "insufficient",
                    risk="high" if complete else "medium",
                    before_responsibility_ids=[previous.id],
                    matching_method=method,
                    similarity=match.score,
                    next_step="Запросите полный регламент после реорганизации и уточните нового владельца функции.",
                )
            )
            if match.needs_review:
                findings[-1].explanation = match.explanation + " Исчезновение функции не доказано."
            continue
        matched_new.add(current.id)
        new_owner, new_department = _owners(after, current)
        if normalize(old_department) != normalize(new_department):
            findings.append(
                Finding(
                    category=Category.TRANSFERRED_FUNCTION,
                    title=f"Передача функции: {previous.title}",
                    department=new_department,
                    before=old_owner,
                    after=new_owner,
                    explanation="Сопоставленные обязанности закреплены за разными подразделениями до и после реорганизации. Проверьте передачу полномочий и ресурсов.",
                    evidence=_unique_refs(
                        _owner_refs(before, previous), _owner_refs(after, current)
                    ),
                    confidence="supported" if normalize(previous.title + " " + previous.description) == normalize(current.title + " " + current.description) else "tentative",
                    before_responsibility_ids=[previous.id],
                    after_responsibility_ids=[current.id],
                    matching_method=method,
                    similarity=match.score,
                )
            )

    # Multiple before functions may map to the same after record. Check all lexical
    # equivalents so a duplicated after function is not incorrectly called a new one.
    cross = similarity_matrix(
        [r.title for r in before.responsibilities],
        [r.title for r in after.responsibilities],
        method,
    )
    for j, responsibility in enumerate(after.responsibilities):
        has_equivalent = responsibility.id in matched_new
        if method == "hybrid" and not has_equivalent:
            # One-to-many exact continuity is possible when a function gains owners.
            has_equivalent = any(
                normalize(responsibility.title + " " + responsibility.description)
                == normalize(new[key].title + " " + new[key].description)
                for key in matched_new
            )
        if len(before.responsibilities) and method != "hybrid":
            has_equivalent = has_equivalent or bool((cross[:, j] >= MATCH_THRESHOLD).any())
        if has_equivalent:
            continue
        owner, department = _owners(after, responsibility)
        complete = before.coverage == "complete" and not any(m.needs_review for m in matches)
        findings.append(
            Finding(
                category=Category.ADDED_FUNCTION if complete else Category.INSUFFICIENT_EVIDENCE,
                title=("Новая функция: " if complete else "Возможно новая функция: ")
                + responsibility.title,
                department=department,
                before="Эквивалент в документах до не найден",
                after=owner,
                explanation=(
                    "В наборе документов до, отмеченном как полный, эквивалент не обнаружен. Функция явно присутствует в документах после."
                    if complete
                    else "Обязанность присутствует после, но полнота документов до не подтверждена. Её появление требует проверки."
                ),
                evidence=_owner_refs(after, responsibility),
                confidence="tentative" if complete else "insufficient",
                risk="low",
                after_responsibility_ids=[responsibility.id],
                matching_method=method,
                next_step="Подтвердите, что функция отсутствовала в прежнем полном регламенте.",
            )
        )

    _role_changes(before, after, mapping, findings, method)
    _overlaps(after, findings, method)
    _explicit_conflicts(after, findings, method)
    _structural_changes(before, after, findings, method)
    if before.warnings or after.warnings:
        findings.append(
            Finding(
                category=Category.INSUFFICIENT_EVIDENCE,
                title="Извлечение требует проверки",
                department="Все подразделения",
                explanation="Во время извлечения некоторые фрагменты были отклонены или не дали подтверждённых фактов. Проверьте предупреждения структуры перед окончательными выводами.",
                evidence=[],
                confidence="insufficient",
                risk="medium",
                matching_method=method,
                next_step="Откройте структуры до и после и исправьте пропуски по исходным документам.",
            )
        )
    return findings


def _role_changes(
    before: OrganizationSnapshot,
    after: OrganizationSnapshot,
    mapping: dict[str, str],
    findings: list[Finding],
    method: str,
) -> None:
    old_deps = {d.id: d.name for d in before.departments}
    new_deps = {d.id: d.name for d in after.departments}
    used = set()
    for previous in before.positions:
        duties = set(previous.responsibility_ids)
        if not duties:
            continue
        mapped = {mapping[r] for r in duties if r in mapping}
        for current in after.positions:
            if normalize(old_deps[previous.department_id]) != normalize(
                new_deps[current.department_id]
            ):
                continue
            current_duties = set(current.responsibility_ids)
            overlap = len(mapped & current_duties) / max(len(duties), len(current_duties), 1)
            key = (previous.id, current.id)
            if (
                overlap < 0.6
                or normalize(previous.title) == normalize(current.title)
                or key in used
            ):
                continue
            used.add(key)
            findings.append(
                Finding(
                    category=Category.RENAMED_ROLE,
                    title=f"Возможное переименование: {current.title}",
                    department=new_deps[current.department_id],
                    before=previous.title,
                    after=current.title,
                    explanation="В одном подразделении названия должностей отличаются, а большинство сопоставленных обязанностей сохраняется. Это кандидат на переименование роли.",
                    evidence=_refs(previous, current),
                    confidence="tentative",
                    risk="low",
                    before_responsibility_ids=sorted(duties),
                    after_responsibility_ids=sorted(current_duties),
                    matching_method=method,
                    next_step="Сверьте штатное расписание и подтвердите преемственность должности.",
                )
            )


def _overlaps(snapshot: OrganizationSnapshot, findings: list[Finding], method: str) -> None:
    responsibilities = snapshot.responsibilities
    for responsibility in responsibilities:
        if (
            responsibility.ownership == "exclusive"
            and len(set(responsibility.assigned_position_ids)) > 1
        ):
            owners, department = _owners(snapshot, responsibility)
            findings.append(
                Finding(
                    category=Category.POTENTIAL_CONFLICT,
                    title=f"Исключительная функция назначена нескольким владельцам: {responsibility.title}",
                    department=department,
                    after=owners,
                    explanation="Одна запись явно задаёт исключительную ответственность, но назначает несколько разных владельцев. Уточните, кто отвечает за окончательное решение.",
                    evidence=_owner_refs(snapshot, responsibility),
                    confidence="tentative",
                    risk="high",
                    after_responsibility_ids=[responsibility.id],
                    matching_method=method,
                    next_step="Уточните единичного ответственного либо исправьте тип ответственности на совместный.",
                )
            )
    matrix = similarity_matrix(
        [r.title for r in responsibilities], [r.title for r in responsibilities], "tfidf"
    )
    for i, left in enumerate(responsibilities):
        for j in range(i + 1, len(responsibilities)):
            right = responsibilities[j]
            if matrix[i, j] < DUPLICATE_THRESHOLD:
                continue
            owners_left, owners_right = (
                set(left.assigned_position_ids),
                set(right.assigned_position_ids),
            )
            if not owners_left or not owners_right or owners_left == owners_right:
                continue
            if left.ownership == "shared" or right.ownership == "shared":
                continue
            left_owner, department = _owners(snapshot, left)
            right_owner, _ = _owners(snapshot, right)
            findings.append(
                Finding(
                    category=Category.DUPLICATED_FUNCTION,
                    title=f"Пересечение ответственности: {left.title}",
                    department=department,
                    before=left_owner,
                    after=right_owner,
                    explanation="В структуре после похожие обязанности закреплены за несколькими владельцами. Это возможное пересечение; совместная работа сама по себе не является нарушением.",
                    evidence=_unique_refs(
                        _owner_refs(snapshot, left), _owner_refs(snapshot, right)
                    ),
                    confidence="tentative",
                    risk="medium",
                    after_responsibility_ids=[left.id, right.id],
                    matching_method=method,
                    similarity=float(matrix[i, j]),
                    next_step="Уточните RACI: кто отвечает за результат, кто исполняет и кто согласует.",
                )
            )
            if left.ownership == right.ownership == "exclusive":
                findings.append(
                    Finding(
                        category=Category.POTENTIAL_CONFLICT,
                        title=f"Несколько исключительных владельцев: {left.title}",
                        department=department,
                        before=left_owner,
                        after=right_owner,
                        explanation="Обе записи явно помечают совпадающую функцию как исключительную ответственность разных владельцев. Возможен конфликт полномочий; требуется решение владельца процесса.",
                        evidence=_unique_refs(
                            _owner_refs(snapshot, left), _owner_refs(snapshot, right)
                        ),
                        confidence="tentative",
                        risk="high",
                        after_responsibility_ids=[left.id, right.id],
                        matching_method=method,
                        next_step="Проверьте формулировки об исключительных полномочиях и назначьте ответственного.",
                    )
                )


def _explicit_conflicts(
    snapshot: OrganizationSnapshot, findings: list[Finding], method: str
) -> None:
    def positive(value: str) -> str:
        return " ".join(
            token
            for token in normalize(value).split()
            if token not in {"не", "без", "not", "no", "never", "емес", "do", "does", "must"}
        )

    responsibilities = snapshot.responsibilities
    for i, left in enumerate(responsibilities):
        for right in responsibilities[i + 1 :]:
            if (
                not left.assigned_position_ids
                or not right.assigned_position_ids
                or set(left.assigned_position_ids) == set(right.assigned_position_ids)
                or not negation_mismatch(left.title, right.title)
                or positive(left.title) != positive(right.title)
                or not positive(left.title)
            ):
                continue
            left_owner, department = _owners(snapshot, left)
            right_owner, _ = _owners(snapshot, right)
            findings.append(
                Finding(
                    category=Category.POTENTIAL_CONFLICT,
                    title=f"Противоположные требования: {left.title}",
                    department=department,
                    before=left_owner,
                    after=right_owner,
                    explanation="У разных владельцев обнаружены утверждение и отрицание одной функции. Область действия требований может различаться; необходимо уточнение.",
                    evidence=_unique_refs(
                        _owner_refs(snapshot, left), _owner_refs(snapshot, right)
                    ),
                    confidence="tentative",
                    risk="high",
                    after_responsibility_ids=[left.id, right.id],
                    matching_method=method,
                    next_step="Уточните область действия, исключения и приоритет противоречащих требований.",
                )
            )


def _structural_changes(
    before: OrganizationSnapshot, after: OrganizationSnapshot, findings: list[Finding], method: str
) -> None:
    old_counts = Counter(normalize(d.name) for d in before.departments)
    new_counts = Counter(normalize(d.name) for d in after.departments)
    ambiguous = {name for name, count in (old_counts | new_counts).items() if count > 1}
    if ambiguous:
        entities = [d for d in [*before.departments, *after.departments] if normalize(d.name) in ambiguous]
        findings.append(Finding(category=Category.INSUFFICIENT_EVIDENCE,
            title="Одинаковые названия подразделений требуют проверки",
            explanation="Несколько подразделений имеют одинаковое нормализованное название. Автоматическое сравнение их подчинения по названию пропущено, чтобы не объединить разные сущности.",
            evidence=_refs(*entities), confidence="insufficient", matching_method=method,
            next_step="Сопоставьте подразделения по контексту и родительской структуре."))
    old = {normalize(d.name): d for d in before.departments if normalize(d.name) not in ambiguous}
    new = {normalize(d.name): d for d in after.departments if normalize(d.name) not in ambiguous}
    old_by_id = {d.id: d for d in before.departments}
    new_by_id = {d.id: d for d in after.departments}
    for name in sorted(old.keys() - new.keys()):
        department = old[name]
        findings.append(
            Finding(
                category=Category.STRUCTURAL_CHANGE,
                title=f"Подразделение не найдено после: {department.name}",
                department=department.name,
                before=department.name,
                explanation="Название подразделения присутствует до и не обнаружено после. Возможны удаление, слияние или переименование; причина по одному отсутствию названия не определяется.",
                evidence=_refs(department),
                confidence="tentative" if after.coverage == "complete" else "insufficient",
                matching_method=method,
                next_step="Сверьте приказ о реорганизации и укажите преемника подразделения.",
            )
        )
    for name in sorted(new.keys() - old.keys()):
        department = new[name]
        findings.append(
            Finding(
                category=Category.STRUCTURAL_CHANGE,
                title=f"Подразделение в структуре после: {department.name}",
                department=department.name,
                after=department.name,
                explanation="Название подразделения присутствует после и не обнаружено до. Документы подтверждают изменение состава названий, но сами по себе не доказывают создание нового подразделения.",
                evidence=_refs(department),
                confidence="tentative" if before.coverage == "complete" else "insufficient",
                risk="low",
                matching_method=method,
                next_step="Проверьте, создано ли подразделение впервые или является преемником другого.",
            )
        )
    for name in sorted(old.keys() & new.keys()):
        previous, current = old[name], new[name]
        old_parent = old_by_id.get(previous.parent_department_id)
        new_parent = new_by_id.get(current.parent_department_id)
        old_parent_name = old_parent.name if old_parent else "Не указано"
        new_parent_name = new_parent.name if new_parent else "Не указано"
        if normalize(old_parent_name) != normalize(new_parent_name):
            findings.append(
                Finding(
                    category=Category.STRUCTURAL_CHANGE,
                    title=f"Изменение подчинения: {current.name}",
                    department=current.name,
                    before=old_parent_name,
                    after=new_parent_name,
                    explanation="В документах изменилось указанное родительское подразделение. Если одна из сторон не заполнена, подтвердите изменение по полному регламенту.",
                    evidence=_refs(previous, current),
                    confidence="supported" if old_parent and new_parent else "insufficient",
                    matching_method=method,
                )
            )
