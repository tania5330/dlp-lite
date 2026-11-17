from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.file import File
from app.models.finding import DataFinding
from app.models.user import User
from app.schemas.finding import BulkDismissRequest, FindingRead
from app.services.audit_service import AuditService
from app.services.false_positive_service import FalsePositiveService
from app.services.remediation.service import RemediationService

router = APIRouter(prefix="/findings", tags=["findings"])


def _serialize(finding: DataFinding, path: str | None) -> dict:
    data = FindingRead.model_validate(finding).model_dump()
    data["file_path"] = path
    return data


async def _get_owned_finding(db: AsyncSession, finding_id: int, user: User) -> DataFinding:
    stmt = (
        select(DataFinding, File.path)
        .join(File, DataFinding.file_id == File.id)
        .where(DataFinding.id == finding_id)
    )
    if not user.is_superadmin:
        stmt = stmt.where(File.organization_id == user.organization_id)
    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(404, detail={"code": "DLP-FIND-404", "message": "Hallazgo no encontrado"})
    return row[0]


@router.get("")
async def list_findings(
    page: int = Query(1, ge=1), size: int = Query(25, ge=1, le=200),
    severity: str | None = None, status: str | None = None,
    category: str | None = None, data_type: str | None = None, q: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FINDING_READ)),
):
    org_id = user.organization_id
    stmt = (
        select(DataFinding, File.path)
        .join(File, DataFinding.file_id == File.id)
        .where(File.organization_id == org_id)
    )
    if severity:
        stmt = stmt.where(DataFinding.severity == severity)
    if status:
        stmt = stmt.where(DataFinding.status == status)
    if category:
        stmt = stmt.where(DataFinding.category == category)
    if data_type:
        stmt = stmt.where(DataFinding.data_type == data_type)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(File.path.ilike(like), DataFinding.data_type.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (await db.execute(
        stmt.order_by(DataFinding.id.desc()).offset((page - 1) * size).limit(size)
    )).all()

    by_severity = dict((await db.execute(
        select(DataFinding.severity, func.count(DataFinding.id))
        .join(File, DataFinding.file_id == File.id)
        .where(File.organization_id == org_id)
        .group_by(DataFinding.severity)
    )).all())

    return {
        "items": [_serialize(f, path) for f, path in rows],
        "total": total, "page": page, "size": size,
        "facets": {"by_severity": by_severity},
    }


@router.get("/{finding_id}")
async def get_finding(
    finding_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FINDING_READ)),
):
    finding = await _get_owned_finding(db, finding_id, user)
    path = (await db.execute(select(File.path).where(File.id == finding.file_id))).scalar_one_or_none()
    return _serialize(finding, path)


@router.post("/{finding_id}/dismiss")
async def dismiss_finding(
    finding_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FINDING_DISMISS)),
):
    finding = await _get_owned_finding(db, finding_id, user)
    reason = payload.get("reason") or "Marcado como falso positivo"
    finding.status = "false_positive"
    await FalsePositiveService(db).register(
        org_id=user.organization_id or 0, finding_id=finding.id,
        data_type=finding.data_type, pattern=finding.snippet or "",
        reason=reason, actor_id=user.id,
    )
    return {"status": "false_positive", "finding_id": finding.id}


@router.post("/{finding_id}/quarantine")
async def quarantine_finding(
    finding_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REMEDIATION_EXECUTE)),
):
    finding = await _get_owned_finding(db, finding_id, user)
    svc = RemediationService(db)
    return await svc.quarantine_finding(finding.id, actor_id=user.id, actor_username=user.username)


@router.post("/{finding_id}/restore")
async def restore_finding(
    finding_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REMEDIATION_EXECUTE)),
):
    finding = await _get_owned_finding(db, finding_id, user)
    svc = RemediationService(db)
    return await svc.restore_finding(finding.id, actor_id=user.id, actor_username=user.username)


@router.post("/{finding_id}/tag")
async def tag_finding(
    finding_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REMEDIATION_EXECUTE)),
):
    finding = await _get_owned_finding(db, finding_id, user)
    tags = [str(t).strip() for t in (payload.get("tags") or []) if str(t).strip()]
    return await RemediationService(db).tag_finding(
        finding.id, tags, actor_id=user.id, actor_username=user.username
    )


@router.post("/bulk-dismiss")
async def bulk_dismiss(
    payload: BulkDismissRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FINDING_DISMISS)),
):
    svc = FalsePositiveService(db)
    updated = 0
    for fid in payload.ids:
        finding = (await db.execute(
            select(DataFinding).where(DataFinding.id == fid)
        )).scalar_one_or_none()
        if finding is None:
            continue
        finding.status = "false_positive"
        await svc.register(
            org_id=user.organization_id or 0, finding_id=fid,
            data_type=finding.data_type, pattern=finding.snippet or "",
            reason=payload.reason, actor_id=user.id,
        )
        updated += 1
    await AuditService(db).record(
        user_id=user.id, username=user.username, module="findings",
        action="bulk_dismiss", extra={"count": updated, "reason": payload.reason},
    )
    return {"updated": updated}
