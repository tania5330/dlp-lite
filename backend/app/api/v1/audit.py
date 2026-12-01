from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.audit import AuditLog
from app.models.user import User
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])

EXPORT_COLUMNS = [
    "id", "created_at", "user_id", "username", "module", "action",
    "method", "path", "status_code", "ip", "request_id", "duration_ms", "error",
]


def _row_dict(r: AuditLog) -> dict:
    return {
        "id": r.id,
        "user_id": r.user_id,
        "module": r.module,
        "action": r.action,
        "method": r.method,
        "path": r.path,
        "username": r.username,
        "status_code": r.status_code,
        "ip": r.ip,
        "request_id": r.request_id,
        "duration_ms": r.duration_ms,
        "error": r.error,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def _filters(
    module: str | None,
    action: str | None,
    username: str | None,
    date_from: date | None = None,
    date_to: date | None = None,
    only_errors: bool = False,
):
    conditions = []
    if module:
        conditions.append(AuditLog.module == module)
    if action:
        conditions.append(AuditLog.action == action)
    if username:
        conditions.append(AuditLog.username.ilike(f"%{username}%"))
    if date_from:
        conditions.append(AuditLog.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
    if date_to:
        conditions.append(AuditLog.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc))
    if only_errors:
        conditions.append(AuditLog.status_code >= 400)
    return conditions


@router.get("")
async def list_audit(
    page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=500),
    module: str | None = None, action: str | None = None, username: str | None = None,
    date_from: date | None = None, date_to: date | None = None, only_errors: bool = False,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.AUDIT_READ)),
):
    conditions = _filters(module, action, username, date_from, date_to, only_errors)
    total = (await db.execute(
        select(func.count(AuditLog.id)).where(*conditions)
    )).scalar_one()
    rows = (await db.execute(
        select(AuditLog).where(*conditions)
        .order_by(AuditLog.id.desc()).offset((page - 1) * size).limit(size)
    )).scalars().all()
    return {"items": [_row_dict(r) for r in rows], "total": total}


@router.get("/activity")
async def audit_activity(
    date_from: date | None = None, date_to: date | None = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.AUDIT_READ)),
):
    """Resumen agregado de la actividad del sistema por usuario."""
    conditions = _filters(None, None, None, date_from, date_to)
    user_col = func.coalesce(AuditLog.username, "—").label("username")
    rows = (await db.execute(
        select(
            user_col,
            func.count(AuditLog.id).label("actions"),
            func.count(AuditLog.id).filter(AuditLog.action == "login").label("logins"),
            func.sum(case((AuditLog.status_code >= 400, 1), else_=0)).label("errors"),
            func.max(AuditLog.created_at).label("last_access"),
        )
        .where(*conditions)
        .group_by(user_col)
        .order_by(func.count(AuditLog.id).desc())
    )).all()
    return {
        "items": [
            {
                "username": r.username,
                "actions": int(r.actions or 0),
                "logins": int(r.logins or 0),
                "errors": int(r.errors or 0),
                "last_access": r.last_access.isoformat() if r.last_access else None,
            }
            for r in rows
        ]
    }


@router.get("/export")
async def export_audit(
    fmt: str = Query("csv", pattern="^(csv|json)$"),
    module: str | None = None, action: str | None = None, username: str | None = None,
    date_from: date | None = None, date_to: date | None = None, only_errors: bool = False,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.AUDIT_EXPORT)),
):
    """Exporta la bitácora de auditoría (inmutable) en CSV o JSON."""
    rows = (await db.execute(
        select(AuditLog).where(*_filters(module, action, username, date_from, date_to, only_errors)).order_by(AuditLog.id.asc())
    )).scalars().all()
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    if fmt == "json":
        import json
        payload = json.dumps([_row_dict(r) for r in rows], ensure_ascii=False, indent=2)
        return StreamingResponse(
            iter([payload]), media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="audit_{stamp}.json"'},
        )

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(_row_dict(r))
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="audit_{stamp}.csv"'},
    )


@router.get("/verify")
async def verify_chain(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.AUDIT_READ)),
):
    ok, failed_id = await AuditService(db).verify_chain()
    total = (await db.execute(select(func.count(AuditLog.id)))).scalar_one()
    return {"ok": ok, "failed_id": failed_id, "entries": total}

