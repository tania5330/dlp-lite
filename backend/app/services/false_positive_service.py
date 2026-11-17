from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.false_positive import FalsePositive
from app.services.audit_service import AuditService


class FalsePositiveService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def register(self, *, org_id: int, finding_id: int, data_type: str, pattern: str, reason: str, actor_id: int) -> FalsePositive:
        fp = FalsePositive(
            organization_id=org_id,
            finding_id=finding_id,
            data_type=data_type,
            pattern=pattern,
            reason=reason,
            created_by=actor_id,
        )
        self.db.add(fp)
        await self.db.flush()
        await AuditService(self.db).record(
            user_id=actor_id, username=None, module="false_positive",
            action="register", extra={"finding_id": finding_id, "data_type": data_type},
        )
        return fp

    async def list_for_org(self, org_id: int) -> list[FalsePositive]:
        stmt = select(FalsePositive).where(
            FalsePositive.organization_id == org_id
        ).order_by(FalsePositive.created_at.desc())
        return list((await self.db.execute(stmt)).scalars())

    async def match(self, org_id: int, data_type: str, snippet: str) -> FalsePositive | None:
        stmt = select(FalsePositive).where(
            FalsePositive.organization_id == org_id,
            FalsePositive.data_type == data_type,
        )
        for fp in (await self.db.execute(stmt)).scalars():
            if fp.pattern and fp.pattern in snippet:
                fp.hits += 1
                return fp
        return None
