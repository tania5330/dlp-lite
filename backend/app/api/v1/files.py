from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.file import File
from app.models.finding import DataFinding
from app.models.repository import Repository
from app.models.user import User

router = APIRouter(prefix="/files", tags=["files"])


@router.get("")
async def list_files(
    page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=500),
    scan_status: str | None = None,
    repository_id: int | None = None,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FILE_READ)),
):
    conditions = [File.organization_id == user.organization_id]
    if scan_status:
        conditions.append(File.scan_status == scan_status)
    if repository_id:
        conditions.append(File.repository_id == repository_id)
    if q:
        conditions.append(or_(File.path.ilike(f"%{q}%"), File.hash.ilike(f"%{q}%")))

    total = (await db.execute(
        select(func.count(File.id)).where(*conditions)
    )).scalar_one()

    finding_count = (
        select(DataFinding.file_id, func.count(DataFinding.id).label("n"))
        .group_by(DataFinding.file_id)
        .subquery()
    )

    rows = (await db.execute(
        select(
            File,
            Repository.name,
            func.coalesce(finding_count.c.n, 0),
        )
        .join(Repository, File.repository_id == Repository.id)
        .outerjoin(finding_count, finding_count.c.file_id == File.id)
        .where(*conditions)
        .order_by(File.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    )).all()

    return {
        "items": [
            {
                "id": f.id,
                "path": f.path,
                "hash": f.hash,
                "size": f.size,
                "scan_status": f.scan_status,
                "repository_id": f.repository_id,
                "repository_name": repo_name,
                "findings": n,
                "last_modified": f.last_modified.isoformat() if f.last_modified else None,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f, repo_name, n in rows
        ],
        "total": total,
        "page": page,
        "size": size,
    }
