from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.file import File
from app.models.finding import DataFinding
from app.models.remediation import RemediationAction
from app.models.user import User

router = APIRouter(prefix="/remediation", tags=["remediation"])


@router.get("")
async def list_actions(
    page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=200),
    action_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REMEDIATION_READ)),
):
    stmt = (
        select(RemediationAction, DataFinding.data_type, DataFinding.severity, File.path)
        .join(DataFinding, RemediationAction.finding_id == DataFinding.id)
        .join(File, DataFinding.file_id == File.id)
        .where(File.organization_id == user.organization_id)
    )
    if action_type:
        stmt = stmt.where(RemediationAction.action_type == action_type)

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (await db.execute(
        stmt.order_by(RemediationAction.id.desc()).offset((page - 1) * size).limit(size)
    )).all()
    return {
        "items": [
            {
                "id": a.id, "finding_id": a.finding_id, "action_type": a.action_type,
                "details": a.details, "actor_username": a.actor_username,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "data_type": d_type, "severity": sev, "file_path": path,
            }
            for a, d_type, sev, path in rows
        ],
        "total": total, "page": page, "size": size,
    }


@router.get("/quarantine")
async def list_quarantine(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REMEDIATION_READ)),
):
    rows = (await db.execute(
        select(File, func.count(DataFinding.id))
        .join(DataFinding, DataFinding.file_id == File.id)
        .where(File.organization_id == user.organization_id, File.scan_status == "quarantined")
        .group_by(File.id)
        .order_by(File.id.desc())
    )).all()
    return {
        "items": [
            {
                "file_id": f.id, "path": f.path, "hash": f.hash, "size": f.size,
                "scan_status": f.scan_status, "findings": count,
            }
            for f, count in rows
        ]
    }
