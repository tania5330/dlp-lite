from __future__ import annotations

import asyncio
import logging

from app.db.session import SessionLocal
from app.services.scan_pipeline import run_scan
from app.services.scheduler_service import SchedulerService
from app.workers.celery_app import celery_app
from app.workers.retry_policy import ScanTask

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks_scan.scan_repository", base=ScanTask)
def scan_repository(repository_id: int) -> dict:
    """Escanea un repositorio completo (encolado por la API o el planificador)."""

    async def _run() -> dict:
        async with SessionLocal() as db:
            run = await run_scan(db, repository_id)
            return {
                "scan_run_id": run.id,
                "repository_id": repository_id,
                "files_processed": run.files_processed,
                "status": run.status,
            }

    return asyncio.run(_run())


@celery_app.task(name="app.workers.tasks_scan.dispatch_due_repositories")
def dispatch_due_repositories() -> dict:
    """Encola el escaneo de los repositorios dentro de su ventana horaria."""

    async def _run() -> list[dict]:
        async with SessionLocal() as db:
            due = await SchedulerService(db).due_repositories()
            return [{"repo_id": r.id, "name": r.name, "type": r.type} for r, _ in due]

    result = asyncio.run(_run())
    for item in result:
        scan_repository.apply_async(args=[item["repo_id"]], queue="scan")
    logger.info("Repos en ventana encolados: %s", result)
    return {"due": result}
