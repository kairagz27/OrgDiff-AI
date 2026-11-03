"""Persistent single-machine queue: leases, heartbeat, atomic claims and fenced commits.

Jobs survive API restart. Processing is at least once; one transaction replaces
outputs only when the worker still owns the lease token. No distributed guarantee
or FastAPI BackgroundTasks is implied.
"""
import logging
import threading
import time

from sqlalchemy import delete, select, update

from app.config import Settings, make_provider
from app.models import FindingRecord, Job, Project, Snapshot, now, uid
from app.schemas import OrganizationSnapshot
from app.services import all_blocks, save_snapshot

logger = logging.getLogger("orgdiff.worker")


class Worker:
    def __init__(self, sessions, settings: Settings, provider=None):
        self.sessions = sessions
        self.settings = settings
        self.provider = provider if provider is not None else make_provider(settings)
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        self.thread = threading.Thread(target=self.run, name="orgdiff-worker", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2)

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                if not self.run_once():
                    self.stop_event.wait(0.5)
            except Exception:
                logger.exception("queue_poll_failed")
                self.stop_event.wait(2)

    def claim(self) -> tuple[str, str] | None:
        with self.sessions.begin() as db:
            # Only expired claims can be recovered; another live worker keeps its lease.
            expired = list(db.scalars(select(Job).where(Job.status == "running", Job.lease_until < time.time())))
            for job in expired:
                condition = (Job.id == job.id, Job.status == "running", Job.lease_until < time.time())
                if job.attempts >= 3:
                    db.execute(update(Job).where(*condition).values(status="failed", error="Задача прерывалась трижды. Запустите обработку повторно.", stage="Ошибка восстановления", updated_at=now(), worker_token=None))
                else:
                    db.execute(update(Job).where(*condition).values(status="queued", stage="Восстановление после прерывания", updated_at=now(), worker_token=None))
            candidate = db.scalar(select(Job).where(Job.status == "queued").order_by(Job.created_at).limit(1))
            if not candidate:
                return None
            token = uid()
            result = db.execute(update(Job).where(Job.id == candidate.id, Job.status == "queued").values(
                status="running", stage="Подготовка данных", progress=5, worker_token=token,
                attempts=Job.attempts + 1, lease_until=time.time() + self.settings.job_lease_seconds, updated_at=now(), error=None,
            ))
            return (candidate.id, token) if result.rowcount == 1 else None

    def progress(self, job_id: str, token: str, stage: str, value: int) -> None:
        with self.sessions.begin() as db:
            db.execute(update(Job).where(Job.id == job_id, Job.worker_token == token, Job.status == "running").values(
                stage=stage, progress=max(5, min(95, value)), updated_at=now(), lease_until=time.time() + self.settings.job_lease_seconds,
            ))

    def heartbeat(self, job_id: str, token: str, done: threading.Event) -> None:
        while not done.wait(10):
            try:
                with self.sessions.begin() as db:
                    db.execute(update(Job).where(Job.id == job_id, Job.worker_token == token, Job.status == "running").values(
                        lease_until=time.time() + self.settings.job_lease_seconds, updated_at=now()))
            except Exception:
                logger.exception("job_heartbeat_failed", extra={"job_id": job_id})

    def run_once(self) -> bool:
        claim = self.claim()
        if claim is None:
            return False
        job_id, token = claim
        done = threading.Event()
        heartbeat_thread = threading.Thread(target=self.heartbeat, args=(job_id, token, done), daemon=True)
        heartbeat_thread.start()
        started = time.perf_counter()
        try:
            self.process(job_id, token)
            logger.info("job_completed", extra={"job_id": job_id, "elapsed_ms": round((time.perf_counter() - started) * 1000)})
        except Exception as exc:
            logger.exception("job_failed", extra={"job_id": job_id})
            message = str(exc)[:1000] if isinstance(exc, (ValueError, RuntimeError)) else "Ошибка обработки. Проверьте формат данных и доступность локальной модели."
            with self.sessions.begin() as db:
                db.execute(update(Job).where(Job.id == job_id, Job.worker_token == token, Job.status == "running").values(
                    status="failed", stage="Обработка остановлена", error=message, updated_at=now(), worker_token=None, lease_until=None))
        finally:
            done.set()
            heartbeat_thread.join(timeout=1)
        return True

    def process(self, job_id: str, token: str) -> None:
        from app.analysis import compare_snapshots
        from app.extraction import extract_snapshot, validate_snapshot_sources

        with self.sessions() as db:
            job = db.get(Job, job_id)
            if not job or job.worker_token != token:
                return
            blocks = all_blocks(db, job.project_id, job.side if job.kind == "extract" else None)
            snapshots = {record.side: OrganizationSnapshot.model_validate(record.data) for record in db.scalars(select(Snapshot).where(Snapshot.project_id == job.project_id))}
        def callback(stage, value):
            self.progress(job_id, token, stage, value)
        if job.kind == "extract":
            self.progress(job_id, token, "Извлечение подразделений, ролей и обязанностей", 20)
            snapshot = extract_snapshot(blocks, job.side, self.provider, progress=callback)
            self.progress(job_id, token, "Проверка цитат и связей между сущностями", 90)
            validate_snapshot_sources(snapshot, blocks)
            findings = None
        else:
            if not {"before", "after"}.issubset(snapshots):
                raise ValueError("Сначала извлеките и проверьте обе структуры")
            self.progress(job_id, token, "Сопоставление функций и анализ изменений", 20)
            findings = compare_snapshots(snapshots["before"], snapshots["after"], job.method,
                                         self.provider if job.method == "hybrid" else None, progress=callback)
            self.progress(job_id, token, "Проверка доказательств каждого вывода", 90)
            source_map = {block.id: block for block in blocks}
            for finding in findings:
                for ref in finding.evidence:
                    block = source_map.get(ref.block_id)
                    if not block or ref.document_id != block.document_id or ref.document_name != block.document_name or ref.location != block.location or ref.quote not in block.text:
                        raise ValueError("Вывод содержит непроверяемую ссылку на источник")
        with self.sessions.begin() as db:
            # Fencing guard and output commit share one transaction. A stale worker cannot overwrite.
            guard = db.execute(update(Job).where(Job.id == job_id, Job.worker_token == token, Job.status == "running").values(updated_at=now()))
            if guard.rowcount != 1:
                return
            if findings is None:
                save_snapshot(db, job.project_id, snapshot)
            else:
                db.execute(delete(FindingRecord).where(FindingRecord.project_id == job.project_id))
                for finding in findings:
                    db.add(FindingRecord(id=finding.id, project_id=job.project_id, job_id=job.id,
                                         category=finding.category.value, review_status=finding.review_status,
                                         data=finding.model_dump(mode="json")))
            project = db.get(Project, job.project_id)
            project.updated_at = now()
            db.execute(update(Job).where(Job.id == job_id, Job.worker_token == token).values(
                status="completed", stage="Готово", progress=100, updated_at=now(), worker_token=None, lease_until=None))
