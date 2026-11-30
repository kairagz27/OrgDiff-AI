import csv
import io
import json
import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api_schemas import (
    AnalyzeRequest,
    DocumentOut,
    ExtractRequest,
    FindingReview,
    JobOut,
    ProjectCreate,
    ProjectOut,
)
from app.config import Settings, make_provider
from app.database import Base, build_database
from app.ingestion import MAX_UPLOAD_BYTES
from app.logging_config import configure_logging
from app.models import Document, FindingRecord, Job, Project, Snapshot, uid
from app.schemas import OrganizationSnapshot
from app.security import BodyLimitMiddleware
from app.services import (
    all_blocks,
    invalidate,
    project_or_404,
    project_out,
    require_idle,
    save_snapshot,
    store_document,
    unlink_document,
)
from app.worker import Worker

REPO = Path(__file__).resolve().parents[2]
logger = logging.getLogger("orgdiff.api")


def create_app(
    settings: Settings | None = None, *, initialize_database: bool = False, provider=None
) -> FastAPI:
    settings = settings or Settings()
    upload_limit = min(settings.max_upload_mb * 1024 * 1024, MAX_UPLOAD_BYTES)
    request_limit = upload_limit + 1024 * 1024
    upload_limit_mb = upload_limit // (1024 * 1024)
    engine, sessions = build_database(settings.database_url)
    if initialize_database:
        Base.metadata.create_all(engine)
    llm = provider if provider is not None else make_provider(settings)
    mutation_lock = threading.RLock()
    worker = Worker(sessions, settings, llm)

    @asynccontextmanager
    async def lifespan(application):
        if settings.worker_enabled:
            worker.start()
        yield
        worker.stop()
        engine.dispose()

    application = FastAPI(
        title="OrgDiff AI",
        version="0.1.1",
        lifespan=lifespan,
        description="Local organizational intelligence. Findings require human review.",
    )
    application.state.sessions = sessions
    application.state.settings = settings
    application.state.worker = worker
    application.state.engine = engine
    application.add_middleware(BodyLimitMiddleware, max_bytes=request_limit)
    origins = [
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    application.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"]
    )

    @application.middleware("http")
    async def local_boundary(request: Request, call_next):
        origin = request.headers.get("origin")
        same_origin = str(request.base_url).rstrip("/")
        if (origin and origin not in origins and origin != same_origin) or request.headers.get(
            "sec-fetch-site"
        ) == "cross-site":
            return JSONResponse(
                {"detail": "Доступ разрешён только из локального приложения"}, status_code=403
            )
        length = request.headers.get("content-length")
        if length is not None and (
            not length.isascii() or not length.isdecimal() or int(length) > request_limit
        ):
            return JSONResponse({"detail": "Превышен допустимый размер запроса"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = (
            "no-store" if request.url.path.startswith("/api") else "no-cache"
        )
        if not request.url.path.startswith("/docs"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
            )
        return response

    @application.exception_handler(ValueError)
    async def invalid_input(request: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)[:1200]}, status_code=400)

    @application.exception_handler(RecursionError)
    async def excessive_nesting(request: Request, exc: RecursionError):
        return JSONResponse(
            {"detail": "Превышена допустимая вложенность входного JSON."}, status_code=400
        )

    @application.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        logger.exception("api_error", extra={"path": request.url.path})
        return JSONResponse(
            {"detail": "Внутренняя ошибка. Подробности находятся в локальном журнале."},
            status_code=500,
        )

    def db_session():
        with sessions() as db:
            yield db

    @application.get("/api/health")
    def health(db: Session = Depends(db_session)):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "version": "0.1.1", "worker_enabled": settings.worker_enabled}

    @application.get("/api/llm/health")
    def llm_health():
        started = time.perf_counter()
        result = llm.health()
        return result | {
            "detail": result.get("message", ""),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    @application.get("/api/settings")
    def read_settings():
        return {
            key: value
            for key, value in settings.model_dump(mode="json").items()
            if key.startswith("llm_") and key != "llm_api_key"
        } | {"max_upload_mb": upload_limit_mb, "local_only": True}

    @application.get("/api/projects", response_model=list[ProjectOut])
    def projects(db: Session = Depends(db_session)):
        return [
            project_out(db, project)
            for project in db.scalars(select(Project).order_by(Project.updated_at.desc()))
        ]

    @application.post("/api/projects", response_model=ProjectOut, status_code=201)
    def create_project(payload: ProjectCreate, db: Session = Depends(db_session)):
        if not payload.name.strip():
            raise HTTPException(422, "Название проекта не может состоять из пробелов")
        project = Project(name=payload.name.strip(), description=payload.description)
        db.add(project)
        db.commit()
        return project_out(db, project)

    @application.post("/api/projects/demo", response_model=ProjectOut, status_code=201)
    def create_demo(db: Session = Depends(db_session)):
        fixture_dir = REPO / "demo"
        # Same upload/parse path as user documents; never seed findings or model answers.
        filenames = {side: f"sever_{side}.json" for side in ("before", "after")}
        if any(not (fixture_dir / name).is_file() for name in filenames.values()):
            raise HTTPException(409, "Создайте демо-файлы: python scripts/demo_generate.py")
        project = Project(
            id=uid(),
            name="Север · Реорганизация",
            description="Вымышленная компания. Синтетические документы для знакомства с OrgDiff AI.",
        )
        paths = []
        try:
            db.add(project)
            db.flush()
            for side, filename in filenames.items():
                document = store_document(
                    db,
                    project.id,
                    side,
                    filename,
                    (fixture_dir / filename).read_bytes(),
                    settings.data_dir,
                )
                paths.append(document.storage_path)
            db.commit()
        except Exception:
            db.rollback()
            for path in paths:
                unlink_document(path, settings.data_dir)
            raise
        return project_out(db, project)

    @application.get("/api/projects/{project_id}", response_model=ProjectOut)
    def get_project(project_id: str, db: Session = Depends(db_session)):
        return project_out(db, project_or_404(db, project_id))

    @application.delete("/api/projects/{project_id}", status_code=204)
    def delete_project(project_id: str, db: Session = Depends(db_session)):
        with mutation_lock:
            project = project_or_404(db, project_id)
            require_idle(db, project_id)
            paths = list(
                db.scalars(select(Document.storage_path).where(Document.project_id == project_id))
            )
            db.delete(project)
            db.commit()
            for path in paths:
                unlink_document(path, settings.data_dir)
        return Response(status_code=204)

    @application.get("/api/projects/{project_id}/documents", response_model=list[DocumentOut])
    def documents(project_id: str, db: Session = Depends(db_session)):
        project_or_404(db, project_id)
        return list(
            db.scalars(
                select(Document)
                .where(Document.project_id == project_id)
                .order_by(Document.created_at)
            )
        )

    @application.post(
        "/api/projects/{project_id}/documents", response_model=DocumentOut, status_code=201
    )
    def upload_document(
        project_id: str,
        file: UploadFile = File(...),
        side: Literal["before", "after"] = Form(...),
        db: Session = Depends(db_session),
    ):
        with mutation_lock:
            project_or_404(db, project_id)
            require_idle(db, project_id)
            data = file.file.read(upload_limit + 1)
            if len(data) > upload_limit:
                raise HTTPException(413, f"Максимальный размер файла: {upload_limit_mb} МБ")
            doc = store_document(db, project_id, side, file.filename or "", data, settings.data_dir)
            try:
                db.commit()
            except Exception:
                db.rollback()
                unlink_document(doc.storage_path, settings.data_dir)
                raise
            return doc

    def find_document(db, project_id, document_id):
        project_or_404(db, project_id)
        doc = db.get(Document, document_id)
        if not doc or doc.project_id != project_id:
            raise HTTPException(404, "Документ не найден")
        return doc

    @application.get("/api/projects/{project_id}/documents/{document_id}/download")
    def download_document(project_id: str, document_id: str, db: Session = Depends(db_session)):
        doc = find_document(db, project_id, document_id)
        path = Path(doc.storage_path).resolve()
        if path.parent != settings.data_dir.resolve() or not path.is_file():
            raise HTTPException(404, "Исходный файл недоступен")
        return FileResponse(path, filename=doc.filename, media_type="application/octet-stream")

    @application.delete("/api/projects/{project_id}/documents/{document_id}", status_code=204)
    def delete_document(project_id: str, document_id: str, db: Session = Depends(db_session)):
        with mutation_lock:
            doc = find_document(db, project_id, document_id)
            require_idle(db, project_id)
            invalidate(db, project_id, doc.side)
            db.delete(doc)
            db.commit()
            unlink_document(doc.storage_path, settings.data_dir)
        return Response(status_code=204)

    @application.get(
        "/api/projects/{project_id}/snapshots",
        response_model=dict[str, OrganizationSnapshot | None],
    )
    def snapshots(project_id: str, db: Session = Depends(db_session)):
        project_or_404(db, project_id)
        result = {"before": None, "after": None}
        for record in db.scalars(select(Snapshot).where(Snapshot.project_id == project_id)):
            result[record.side] = record.data
        return result

    @application.put(
        "/api/projects/{project_id}/snapshots/{side}", response_model=OrganizationSnapshot
    )
    def edit_snapshot(
        project_id: str,
        side: Literal["before", "after"],
        payload: OrganizationSnapshot,
        db: Session = Depends(db_session),
    ):
        from app.extraction import validate_snapshot_sources

        with mutation_lock:
            project_or_404(db, project_id)
            require_idle(db, project_id)
            if payload.side != side:
                raise HTTPException(422, "Сторона структуры не совпадает с адресом запроса")
            validate_snapshot_sources(payload, all_blocks(db, project_id, side))
            save_snapshot(db, project_id, payload)
            db.commit()
        return payload

    def enqueue(db, project_id, kind, side=None, method="hybrid"):
        with mutation_lock:
            project_or_404(db, project_id)
            require_idle(db, project_id)
            if kind == "extract" and not all_blocks(db, project_id, side):
                raise HTTPException(422, "Сначала загрузите документы для выбранной структуры")
            if kind == "analyze":
                sides = set(
                    db.scalars(select(Snapshot.side).where(Snapshot.project_id == project_id))
                )
                if sides != {"before", "after"}:
                    raise HTTPException(422, "Сначала извлеките и проверьте обе структуры")
            job = Job(project_id=project_id, kind=kind, side=side, method=method)
            db.add(job)
            db.commit()
            return job

    @application.post("/api/projects/{project_id}/extract", response_model=JobOut, status_code=202)
    def extract(project_id: str, payload: ExtractRequest, db: Session = Depends(db_session)):
        return enqueue(db, project_id, "extract", side=payload.side)

    @application.post("/api/projects/{project_id}/analyze", response_model=JobOut, status_code=202)
    def analyze(project_id: str, payload: AnalyzeRequest, db: Session = Depends(db_session)):
        return enqueue(db, project_id, "analyze", method=payload.method)

    @application.get("/api/jobs/{job_id}", response_model=JobOut)
    def get_job(job_id: str, db: Session = Depends(db_session)):
        job = db.get(Job, job_id)
        if not job:
            raise HTTPException(404, "Задача не найдена")
        return job

    @application.get("/api/projects/{project_id}/analysis-status", response_model=JobOut | None)
    def analysis_status(project_id: str, db: Session = Depends(db_session)):
        project_or_404(db, project_id)
        return db.scalar(
            select(Job).where(Job.project_id == project_id).order_by(Job.created_at.desc()).limit(1)
        )

    def finding_data(record):
        return record.data | {
            "review_status": record.review_status,
            "review_note": record.review_note,
        }

    @application.get("/api/projects/{project_id}/findings")
    def findings(project_id: str, db: Session = Depends(db_session)):
        project_or_404(db, project_id)
        return [
            finding_data(finding)
            for finding in db.scalars(
                select(FindingRecord)
                .where(FindingRecord.project_id == project_id)
                .order_by(FindingRecord.category, FindingRecord.id)
            )
        ]

    @application.patch("/api/findings/{finding_id}")
    def review(finding_id: str, payload: FindingReview, db: Session = Depends(db_session)):
        with mutation_lock:
            record = db.get(FindingRecord, finding_id)
            if not record:
                raise HTTPException(404, "Вывод не найден")
            require_idle(db, record.project_id)
            # An already running analysis might have completed between the first
            # read and idle check. Re-read after that check before saving review.
            record = db.scalar(
                select(FindingRecord)
                .where(FindingRecord.id == finding_id)
                .execution_options(populate_existing=True)
            )
            if record is None:
                raise HTTPException(404, "Вывод был заменён новым анализом. Обновите список.")
            record.review_status = payload.review_status
            record.review_note = payload.review_note
            db.commit()
            return finding_data(record)

    @application.get("/api/projects/{project_id}/export")
    def export(
        project_id: str, format: Literal["json", "csv"] = "json", db: Session = Depends(db_session)
    ):
        project = project_or_404(db, project_id)
        records = [
            finding_data(f)
            for f in db.scalars(
                select(FindingRecord)
                .where(FindingRecord.project_id == project_id)
                .order_by(FindingRecord.category, FindingRecord.id)
            )
        ]
        headers = {"Content-Disposition": f'attachment; filename="orgdiff-{project_id}.{format}"'}
        if format == "json":
            return Response(
                json.dumps(
                    {
                        "project": project_out(db, project).model_dump(),
                        "findings": records,
                        "snapshots": snapshots(project_id, db),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                media_type="application/json",
                headers=headers,
            )
        buffer = io.StringIO()
        columns = [
            "category",
            "title",
            "department",
            "before",
            "after",
            "explanation",
            "confidence",
            "risk",
            "review_status",
            "review_note",
            "next_step",
            "evidence",
        ]
        writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            row = {
                key: json.dumps(value, ensure_ascii=False)
                if isinstance(value, list)
                else str(value or "")
                for key, value in record.items()
            }
            # Spreadsheet applications interpret formula prefixes even in quoted CSV.
            row = {
                key: "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
                for key, value in row.items()
            }
            writer.writerow(row)
        return Response("\ufeff" + buffer.getvalue(), media_type="text/csv", headers=headers)

    @application.get("/api/demo/files")
    def demo_files():
        fixture_dir = REPO / "demo"
        return [
            {
                "filename": path.name,
                "side": "before"
                if path.stem.endswith("_before")
                else "after"
                if path.stem.endswith("_after")
                else None,
                "url": f"/api/demo/files/{path.name}",
            }
            for path in sorted(fixture_dir.glob("*"))
            if path.suffix in {".csv", ".json", ".docx", ".xlsx"}
        ]

    @application.get("/api/demo/files/{filename}")
    def demo_file(filename: str):
        path = (REPO / "demo" / filename).resolve()
        if (
            path.parent != (REPO / "demo").resolve()
            or path.suffix not in {".csv", ".json", ".docx", ".xlsx"}
            or not path.is_file()
        ):
            raise HTTPException(404, "Демо-файл не найден")
        return FileResponse(path, filename=path.name)

    frontend = REPO / "frontend" / "dist"
    if frontend.is_dir():
        application.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

        @application.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "API endpoint not found")
            return FileResponse(frontend / "index.html")

    return application


configure_logging()
app = create_app()
