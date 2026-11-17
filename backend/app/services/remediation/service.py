from __future__ import annotations

import json
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File
from app.models.finding import DataFinding
from app.models.remediation import RemediationAction
from app.services.audit_service import AuditService
from app.services.remediation.quarantine import QuarantineService
from app.services.remediation.tagger import build_tags

logger = logging.getLogger(__name__)


class RemediationService:
    """Acciones de remediación manuales (cuarentena, restauración, etiquetado)."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.quarantine = QuarantineService()

    async def _get_finding(self, finding_id: int) -> DataFinding:
        finding = (await self.db.execute(
            select(DataFinding).where(DataFinding.id == finding_id)
        )).scalar_one_or_none()
        if finding is None:
            raise HTTPException(404, detail={"code": "DLP-FIND-404", "message": "Hallazgo no encontrado"})
        return finding

    async def _get_file(self, file_id: int) -> File:
        record = (await self.db.execute(select(File).where(File.id == file_id))).scalar_one_or_none()
        if record is None:
            raise HTTPException(404, detail={"code": "DLP-FILE-404", "message": "Archivo no encontrado"})
        return record

    async def quarantine_finding(self, finding_id: int, *, actor_id: int, actor_username: str) -> dict:
        finding = await self._get_finding(finding_id)
        record = await self._get_file(finding.file_id)
        if finding.status == "quarantined":
            return {"status": "already_quarantined", "file": record.path}
        if record.path.startswith(("gdrive://", "smb://")):
            raise HTTPException(
                409, detail={"code": "DLP-REM-409", "message": "Archivo remoto: no se puede mover a cuarentena"}
            )
        dst = self.quarantine.move(record.path, record.organization_id or 0)
        finding.status = "quarantined"
        record.scan_status = "quarantined"
        tags = build_tags(finding.severity, True)
        self.db.add(RemediationAction(
            finding_id=finding.id, action_type="quarantine",
            details=json.dumps({"origin": record.path, "quarantine": dst, "tags": tags}),
            actor_username=actor_username,
        ))
        await AuditService(self.db).record(
            user_id=actor_id, username=actor_username, module="remediation",
            action="quarantine", extra={"finding_id": finding.id, "quarantine": dst},
        )
        await self.db.flush()
        return {"status": "quarantined", "origin": record.path, "quarantine": dst, "tags": tags}

    async def restore_finding(self, finding_id: int, *, actor_id: int, actor_username: str) -> dict:
        finding = await self._get_finding(finding_id)
        record = await self._get_file(finding.file_id)
        action = (await self.db.execute(
            select(RemediationAction)
            .where(RemediationAction.finding_id == finding_id, RemediationAction.action_type == "quarantine")
            .order_by(RemediationAction.id.desc()).limit(1)
        )).scalar_one_or_none()
        if action is None:
            raise HTTPException(409, detail={"code": "DLP-REM-409", "message": "No hay cuarentena que restaurar"})
        try:
            payload = json.loads(action.details or "{}")
        except json.JSONDecodeError:
            payload = {}
        quarantined_path = payload.get("quarantine")
        if not quarantined_path:
            raise HTTPException(409, detail={"code": "DLP-REM-409", "message": "Metadatos de cuarentena inválidos"})
        self.quarantine.restore(quarantined_path, record.path)
        finding.status = "open"
        record.scan_status = "scanned"
        self.db.add(RemediationAction(
            finding_id=finding.id, action_type="restore",
            details=json.dumps({"restored_to": record.path}), actor_username=actor_username,
        ))
        await AuditService(self.db).record(
            user_id=actor_id, username=actor_username, module="remediation",
            action="restore", extra={"finding_id": finding.id, "restored_to": record.path},
        )
        await self.db.flush()
        return {"status": "restored", "restored_to": record.path, "quarantine": quarantined_path}

    async def tag_finding(self, finding_id: int, tags: list[str], *, actor_id: int, actor_username: str) -> dict:
        finding = await self._get_finding(finding_id)
        self.db.add(RemediationAction(
            finding_id=finding.id, action_type="tag",
            details=json.dumps({"tags": tags}), actor_username=actor_username,
        ))
        await AuditService(self.db).record(
            user_id=actor_id, username=actor_username, module="remediation",
            action="tag", extra={"finding_id": finding.id, "tags": tags},
        )
        await self.db.flush()
        return {"status": "tagged", "tags": tags}
