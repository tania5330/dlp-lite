from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.repository import Repository
from app.models.repository_config import RepositoryConfig
from app.models.scan_run import ScanRun
from app.models.user import User
from app.schemas.repository import (
    RepositoryConfigIn, RepositoryCreate, RepositoryOut, RepositoryUpdate, ScanRunOut,
)
from app.services.scan_pipeline import run_scan

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/repositories", tags=["repositories"])


async def _get_repo(db: AsyncSession, repo_id: int, user: User) -> Repository:
    repo = (await db.execute(select(Repository).where(Repository.id == repo_id))).scalar_one_or_none()
    if repo is None:
        raise HTTPException(404, detail={"code": "DLP-REPO-404", "message": "Repositorio no encontrado"})
    if not user.is_superadmin and repo.organization_id != user.organization_id:
        raise HTTPException(403, detail={"code": "DLP-AUTH-006", "message": "Permisos insuficientes"})
    return repo


@router.get("", response_model=list[RepositoryOut])
async def list_repos(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_READ)),
):
    stmt = select(Repository)
    if not user.is_superadmin:
        stmt = stmt.where(Repository.organization_id == user.organization_id)
    rows = (await db.execute(stmt.order_by(Repository.id))).scalars().all()
    return rows


@router.post("", response_model=RepositoryOut, status_code=201)
async def create_repo(
    payload: RepositoryCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_WRITE)),
):
    if user.organization_id is None:
        raise HTTPException(400, detail="El usuario no tiene organización asignada")
    repo = Repository(
        organization_id=user.organization_id, name=payload.name,
        type=payload.type, base_path=payload.base_path, is_active=payload.is_active,
    )
    db.add(repo)
    await db.flush()
    cfg_in = payload.config or RepositoryConfigIn()
    db.add(RepositoryConfig(repository_id=repo.id, **cfg_in.model_dump()))
    await db.flush()
    await db.refresh(repo)
    return repo


@router.get("/{repo_id}", response_model=RepositoryOut)
async def get_repo(
    repo_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_READ)),
):
    return await _get_repo(db, repo_id, user)


@router.patch("/{repo_id}", response_model=RepositoryOut)
async def update_repo(
    repo_id: int,
    payload: RepositoryUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_WRITE)),
):
    repo = await _get_repo(db, repo_id, user)
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(repo, field, value)
    await db.flush()
    await db.refresh(repo)
    return repo


@router.put("/{repo_id}/config")
async def update_config(
    repo_id: int,
    payload: RepositoryConfigIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_WRITE)),
):
    await _get_repo(db, repo_id, user)
    cfg = (await db.execute(
        select(RepositoryConfig).where(RepositoryConfig.repository_id == repo_id)
    )).scalar_one_or_none()
    if cfg is None:
        cfg = RepositoryConfig(repository_id=repo_id)
        db.add(cfg)
    for field, value in payload.model_dump().items():
        setattr(cfg, field, value)
    await db.flush()
    return {"ok": True, "repository_id": repo_id}


@router.post("/{repo_id}/scan")
async def trigger_scan(
    repo_id: int,
    sync: bool = Query(True, description="Ejecutar el escaneo de forma síncrona en la petición"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(
        Permission.REPOSITORY_WRITE, Permission.REMEDIATION_EXECUTE, any_of=True
    )),
):
    repo = await _get_repo(db, repo_id, user)
    if sync:
        run = await run_scan(db, repo.id)
        return {
            "scan_run_id": run.id, "status": run.status,
            "files_processed": run.files_processed, "mode": "sync",
        }
    try:
        from app.workers.tasks_scan import scan_repository
        task = scan_repository.apply_async(args=[repo.id], queue="scan")
        return {"task_id": task.id, "status": "queued", "mode": "async"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo encolar el escaneo (%s); ejecutando en línea", exc)
        run = await run_scan(db, repo.id)
        return {
            "scan_run_id": run.id, "status": run.status,
            "files_processed": run.files_processed, "mode": "sync_fallback",
        }


@router.get("/{repo_id}/runs", response_model=list[ScanRunOut])
async def list_runs(
    repo_id: int,
    limit: int = Query(20, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPOSITORY_READ)),
):
    await _get_repo(db, repo_id, user)
    rows = (await db.execute(
        select(ScanRun).where(ScanRun.repository_id == repo_id)
        .order_by(ScanRun.id.desc()).limit(limit)
    )).scalars().all()
    return rows
