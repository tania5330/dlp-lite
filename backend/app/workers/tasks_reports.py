from __future__ import annotations

import asyncio

from app.db.session import SessionLocal
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks_reports.cleanup_expired_sessions")
def cleanup_expired_sessions() -> dict:
    from datetime import datetime, timezone
    from sqlalchemy import delete
    from app.models.session import UserSession

    async def _run():
        async with SessionLocal() as db:
            await db.execute(
                delete(UserSession).where(UserSession.expires_at < datetime.now(timezone.utc))
            )
            await db.commit()
    asyncio.run(_run())
    return {"ok": True}
