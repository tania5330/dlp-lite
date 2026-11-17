from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repository import Repository
from app.models.repository_config import RepositoryConfig


class SchedulerService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def due_repositories(self) -> list[tuple[Repository, RepositoryConfig]]:
        stmt = select(Repository, RepositoryConfig).join(
            RepositoryConfig, RepositoryConfig.repository_id == Repository.id
        ).where(RepositoryConfig.is_active.is_(True), Repository.is_active.is_(True))
        rows = (await self.db.execute(stmt)).all()
        now = datetime.now(timezone.utc)
        return [(r, c) for r, c in rows if c.window_start_hour <= now.hour < c.window_end_hour]

    @staticmethod
    def should_throttle(cfg: RepositoryConfig, processed_last_minute: int) -> bool:
        return processed_last_minute >= cfg.rate_limit_files_per_min
