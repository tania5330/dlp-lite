from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.core.permissions import Permission, require_permission
from app.models.report import Report
from app.models.user import User
from app.services.reports.service import GENERATORS, render_report

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class ReportCreate(BaseModel):
    kind: str
    filters: dict = {}


@router.post("", status_code=201)
async def create_report(
    payload: ReportCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPORT_READ)),
):
    if payload.kind not in GENERATORS:
        raise HTTPException(400, detail={"code": "DLP-REP-400", "message": "Tipo de reporte inválido"})

    report = Report(organization_id=user.organization_id, kind=payload.kind, filters=payload.filters or {})
    report.status = "processing"
    report.started_at = datetime.now(timezone.utc)
    db.add(report)
    await db.flush()

    ext = GENERATORS[payload.kind][1]
    out_dir = Path(settings.reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{report.id}.{ext}"

    try:
        render_report_sync = await render_report(
            db, user.organization_id or 0, payload.kind, str(out_path), payload.filters or {}
        )
        report.status = "ready"
        report.url = f"/api/v1/reports/{report.id}/download"
        report.finished_at = datetime.now(timezone.utc)
        await db.flush()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Fallo generando reporte %s", report.id)
        report.status = "error"
        report.error = str(exc)
        report.finished_at = datetime.now(timezone.utc)
        await db.flush()
        raise HTTPException(500, detail={"code": "DLP-REP-500", "message": f"Error generando reporte: {exc}"})

    return {
        "id": str(report.id), "status": report.status, "kind": report.kind,
        "url": report.url, "file": os.path.basename(render_report_sync),
    }


@router.get("")
async def list_reports(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPORT_READ)),
):
    rows = (await db.execute(
        select(Report).where(Report.organization_id == user.organization_id).order_by(Report.created_at.desc()).limit(100)
    )).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id), "kind": r.kind, "status": r.status, "url": r.url,
                "error": r.error,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get("/{report_id}")
async def get_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPORT_READ)),
):
    r = (await db.execute(select(Report).where(Report.id == report_id))).scalar_one_or_none()
    if r is None:
        raise HTTPException(404, detail={"code": "DLP-REP-404", "message": "Reporte no encontrado"})
    return {"id": str(r.id), "status": r.status, "url": r.url, "kind": r.kind, "error": r.error}


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.REPORT_READ)),
):
    r = (await db.execute(select(Report).where(Report.id == report_id))).scalar_one_or_none()
    if r is None or r.status != "ready":
        raise HTTPException(404, detail={"code": "DLP-REP-404", "message": "Reporte no disponible"})
    if not user.is_superadmin and r.organization_id != user.organization_id:
        raise HTTPException(403, detail={"code": "DLP-AUTH-006", "message": "Permisos insuficientes"})
    ext = GENERATORS[r.kind][1]
    path = Path(settings.reports_dir) / f"{r.id}.{ext}"
    if not path.is_file():
        raise HTTPException(404, detail={"code": "DLP-REP-404", "message": "Archivo de reporte no encontrado"})
    return FileResponse(
        str(path),
        media_type=MEDIA_TYPES.get(ext, "application/octet-stream"),
        filename=f"dlp-informe-{r.kind}-{str(r.id)[:8]}.{ext}",
    )
