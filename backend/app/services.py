import logging
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api_schemas import JobOut, ProjectOut
from app.models import (
    DepartmentRecord,
    Document,
    FindingRecord,
    Job,
    PositionRecord,
    Project,
    ReportingRelationshipRecord,
    ResponsibilityRecord,
    Snapshot,
    SourceReferenceRecord,
    now,
    uid,
)
from app.schemas import OrganizationSnapshot, SourceBlock

logger = logging.getLogger("orgdiff.storage")


def project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Проект не найден")
    return project


def require_idle(db: Session, project_id: str) -> None:
    if db.scalar(
        select(Job.id).where(Job.project_id == project_id, Job.status.in_(["queued", "running"]))
    ):
        raise HTTPException(
            409, "Дождитесь завершения текущей задачи перед изменением документов или структуры"
        )


def project_out(db: Session, project: Project) -> ProjectOut:
    job = db.scalar(
        select(Job).where(Job.project_id == project.id).order_by(Job.created_at.desc()).limit(1)
    )
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        updated_at=project.updated_at,
        document_count=db.scalar(
            select(func.count()).select_from(Document).where(Document.project_id == project.id)
        )
        or 0,
        finding_count=db.scalar(
            select(func.count())
            .select_from(FindingRecord)
            .where(FindingRecord.project_id == project.id)
        )
        or 0,
        latest_job=JobOut.model_validate(job) if job else None,
    )


def all_blocks(db: Session, project_id: str, side: str | None = None) -> list[SourceBlock]:
    query = select(Document).where(Document.project_id == project_id).order_by(Document.created_at)
    if side:
        query = query.where(Document.side == side)
    return [SourceBlock.model_validate(block) for doc in db.scalars(query) for block in doc.blocks]


def invalidate(db: Session, project_id: str, side: str | None = None) -> None:
    query = delete(Snapshot).where(Snapshot.project_id == project_id)
    if side:
        query = query.where(Snapshot.side == side)
    db.execute(query)
    db.execute(delete(FindingRecord).where(FindingRecord.project_id == project_id))
    project_or_404(db, project_id).updated_at = now()


def save_snapshot(db: Session, project_id: str, snapshot: OrganizationSnapshot) -> None:
    previous = db.scalar(
        select(Snapshot).where(Snapshot.project_id == project_id, Snapshot.side == snapshot.side)
    )
    revision = previous.revision + 1 if previous else 1
    invalidate(db, project_id, snapshot.side)
    record = Snapshot(
        id=uid(),
        project_id=project_id,
        side=snapshot.side,
        revision=revision,
        data=snapshot.model_dump(mode="json"),
    )
    db.add(record)
    db.flush()
    for entity in snapshot.departments:
        db.add(
            DepartmentRecord(
                snapshot_id=record.id,
                entity_id=entity.id,
                name=entity.name,
                parent_department_id=entity.parent_department_id,
                description=entity.description,
            )
        )
    for entity in snapshot.positions:
        db.add(
            PositionRecord(
                snapshot_id=record.id,
                entity_id=entity.id,
                title=entity.title,
                department_id=entity.department_id,
                reports_to_position_id=entity.reports_to_position_id,
                responsibility_ids=entity.responsibility_ids,
            )
        )
    for entity in snapshot.responsibilities:
        db.add(
            ResponsibilityRecord(
                snapshot_id=record.id,
                entity_id=entity.id,
                title=entity.title,
                description=entity.description,
                assigned_position_ids=entity.assigned_position_ids,
                ownership=entity.ownership,
            )
        )
    for entity in snapshot.reporting_relationships:
        db.add(
            ReportingRelationshipRecord(
                snapshot_id=record.id,
                entity_id=entity.id,
                from_position_id=entity.from_position_id,
                to_position_id=entity.to_position_id,
            )
        )
    for kind in ("departments", "positions", "responsibilities", "reporting_relationships"):
        for entity in getattr(snapshot, kind):
            for ref in entity.source_references:
                db.add(
                    SourceReferenceRecord(
                        snapshot_id=record.id,
                        entity_kind=kind,
                        entity_id=entity.id,
                        document_id=ref.document_id,
                        block_id=ref.block_id,
                        location=ref.location,
                        quote=ref.quote,
                    )
                )


def store_document(
    db: Session, project_id: str, side: str, filename: str, data: bytes, data_dir: Path
) -> Document:
    from app.ingestion import ingest_bytes

    if (
        not filename
        or len(filename) > 240
        or any(char in filename for char in ("/", "\\", "\x00", ":"))
        or filename in {".", ".."}
    ):
        raise ValueError("Недопустимое имя файла: передавайте только имя, без пути")
    document_id = uid()
    blocks = ingest_bytes(data, filename, document_id)
    if not blocks:
        raise ValueError(
            "В документе не найден текст. Для сканированных PDF требуется OCR, который не включён"
        )
    target = data_dir.resolve() / f"{document_id}{Path(filename).suffix.lower()}"
    target.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        # Exclusive creation prevents an unexpected identifier collision from
        # overwriting a different stored document. Failed writes can be partial.
        with target.open("xb") as uploaded:
            created = True
            uploaded.write(data)
        record = Document(
            id=document_id,
            project_id=project_id,
            side=side,
            filename=filename,
            format=Path(filename).suffix.lower().lstrip("."),
            size_bytes=len(data),
            storage_path=str(target),
            blocks=[b.model_dump(mode="json") for b in blocks],
            warnings=[],
        )
        db.add(record)
        invalidate(db, project_id, side)
        return record
    except Exception:
        if created:
            try:
                unlink_document(str(target), data_dir)
            except OSError:
                logger.exception("upload_cleanup_failed")
        raise


def unlink_document(path: str, data_dir: Path) -> None:
    target = Path(path).resolve()
    if target.parent != data_dir.resolve():
        raise ValueError("Stored file path is outside configured data directory")
    target.unlink(missing_ok=True)
