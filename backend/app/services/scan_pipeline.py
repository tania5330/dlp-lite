from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.feature_flags import FeatureFlagService
from app.models.file import File
from app.models.finding import DataFinding
from app.models.remediation import RemediationAction
from app.models.repository import Repository
from app.models.repository_config import RepositoryConfig
from app.models.scan_run import ScanRun
from app.services.detectors import merger
from app.services.detectors.patterns import Pattern
from app.services.detectors.regex_detector import detect as regex_detect
from app.services.detectors.semantic import SemanticDetector
from app.services.extractors.factory import extract_text
from app.services.false_positive_service import FalsePositiveService
from app.services.notification_service import NotificationService
from app.services.remediation import policy
from app.services.remediation.quarantine import QuarantineService
from app.services.remediation.tagger import build_tags
from app.services.scanner.base import BaseScanner, ScannedFile
from app.services.scanner.factory import get_scanner
from app.services.scanner.rate_limiter import ScannerRateLimiter
from app.utils.hashing import sha256_hex
from app.utils.ofuscation import ofuscate

logger = logging.getLogger(__name__)

_MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".csv": "text/csv",
    ".txt": "text/plain",
}


def _guess_mime(filename: str) -> str:
    for ext, mime in _MIME_BY_EXT.items():
        if filename.lower().endswith(ext):
            return mime
    return "text/plain"


def _custom_patterns(config: RepositoryConfig) -> list[Pattern]:
    out: list[Pattern] = []
    for item in list(config.custom_regex or []):
        if not isinstance(item, dict) or not item.get("regex"):
            continue
        try:
            out.append(Pattern(
                name=item.get("name", "custom"),
                category=item.get("category", "pii"),
                regex=re.compile(item["regex"], re.IGNORECASE | re.MULTILINE),
                severity=item.get("severity", "medium"),
                confidence=float(item.get("confidence", 0.8)),
            ))
        except re.error as exc:
            logger.warning("Regex personalizada inválida (%s): %s", item.get("name"), exc)
    return out


class ScanPipeline:
    """Orquesta un escaneo completo de un repositorio.

    Descubre archivos, aplica escaneo incremental, extrae texto, detecta
    PII/credenciales/financieros, persiste los hallazgos (con snippets
    ofuscados) y ejecuta la remediación automática según la política.
    """

    def __init__(self, db: AsyncSession, repository: Repository, config: RepositoryConfig) -> None:
        self.db = db
        self.repo = repository
        self.config = config
        self.flags = FeatureFlagService(db)
        self.notifier = NotificationService(self.flags)
        self.quarantine = QuarantineService()
        self.rate_limiter = ScannerRateLimiter(config.rate_limit_files_per_min or 120)

    async def run(self) -> ScanRun:
        org_id = self.repo.organization_id
        run = ScanRun(repository_id=self.repo.id, status="running")
        self.db.add(run)
        await self.db.flush()

        ocr_enabled = await self._flag(org_id, "ocr_enabled")
        semantic_enabled = await self._flag(org_id, "semantic_enabled")
        auto_quarantine = await self._flag(org_id, "auto_quarantine")
        fp_learning = await self._flag(org_id, "false_positive_learning")

        scanner = get_scanner(self.repo.type)
        counters = {"scanned": 0, "skipped": 0, "errors": 0, "findings": 0, "quarantined": 0}

        try:
            for scanned in scanner.iter_files(self.repo.base_path, self.config):
                await self.rate_limiter.acquire()
                try:
                    await self._process_file(scanned, scanner, counters, ocr_enabled, semantic_enabled, auto_quarantine, fp_learning)
                except Exception as exc:  # noqa: BLE001
                    counters["errors"] += 1
                    logger.error("Error procesando %s: %s", scanned.path, exc)
                run.files_processed = counters["scanned"]
                await self.db.commit()
        except Exception as exc:  # noqa: BLE001
            run.status = "error"
            run.finished_at = datetime.now(timezone.utc)
            await self.db.commit()
            logger.error("Escaneo del repositorio %s falló: %s", self.repo.id, exc)
            raise

        run.status = "completed"
        run.finished_at = datetime.now(timezone.utc)
        await self.db.commit()
        logger.info("Escaneo repo=%s finalizado: %s", self.repo.id, counters)
        return run

    async def _flag(self, org_id: int, key: str) -> bool:
        try:
            return await self.flags.is_enabled(org_id, key)
        except Exception:
            return False

    async def _process_file(
        self, scanned: ScannedFile, scanner: BaseScanner, counters: dict,
        ocr_enabled: bool, semantic_enabled: bool, auto_quarantine: bool, fp_learning: bool,
    ) -> None:
        content = scanner.read(scanned)
        if not content:
            counters["skipped"] += 1
            return
        digest = sha256_hex(content)

        existing = (await self.db.execute(
            select(File).where(File.repository_id == self.repo.id, File.path == scanned.path)
        )).scalar_one_or_none()

        if existing is not None and existing.hash == digest:
            counters["skipped"] += 1
            return

        if existing is None:
            record = File(
                organization_id=self.repo.organization_id,
                repository_id=self.repo.id,
                path=scanned.path,
                hash=digest,
                size=scanned.size,
                last_modified=scanned.last_modified,
                scan_status="scanned",
            )
            self.db.add(record)
            await self.db.flush()
        else:
            record = existing
            record.hash = digest
            record.size = scanned.size
            record.last_modified = scanned.last_modified
            record.scan_status = "scanned"
            await self.db.flush()

        counters["scanned"] += 1

        text = await extract_text(
            content, _guess_mime(scanned.path), scanned.path,
            allow_ocr=ocr_enabled, dpi=self.config.ocr_dpi, max_pages=self.config.ocr_max_pages,
        )
        if not text.strip():
            return

        regex_hits = regex_detect(text, _custom_patterns(self.config))
        semantic_hits = []
        if semantic_enabled:
            detector = SemanticDetector()
            try:
                semantic_hits = await detector.classify(text)
            finally:
                await detector._client.aclose()

        merged = merger.merge(regex_hits, semantic_hits)
        merged = self._dedupe(merged)
        if not merged:
            return

        fp_service = FalsePositiveService(self.db)
        created: list[DataFinding] = []
        for hit in merged:
            if fp_learning and await fp_service.match(self.repo.organization_id, hit["data_type"], hit["snippet"]):
                continue
            finding = DataFinding(
                file_id=record.id,
                data_type=hit["data_type"],
                category=hit["category"],
                severity=hit["severity"],
                confidence=hit["confidence"],
                snippet=ofuscate(hit["snippet"], hit["data_type"]),
                source=hit["source"],
                status="open",
            )
            self.db.add(finding)
            created.append(finding)
        if not created:
            return
        await self.db.flush()
        counters["findings"] += len(created)

        max_severity = max(created, key=lambda f: policy.SEVERITY_ORDER.get(f.severity, 0)).severity
        quarantined = False
        if policy.should_quarantine(
            [{"severity": f.severity} for f in created], auto_quarantine
        ):
            quarantined = await self._quarantine(record, scanned, created, max_severity)

        try:
            await self.notifier.notify(
                self.repo.organization_id,
                f"[DLP {max_severity.upper()}] {scanned.path}",
                f"Hallazgos: {', '.join(f.data_type for f in created)}\nUbicación: {scanned.path}\n"
                f"Acción: {'cuarentena' if quarantined else 'solo alerta'}",
                max_severity,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Notificación fallida: %s", exc)

    async def _quarantine(
        self, record: File, scanned: ScannedFile, findings: list[DataFinding], severity: str,
    ) -> bool:
        tags = build_tags(severity, True)
        if not scanned.local_path:
            # Archivos remotos (Drive/SMB-url) no se pueden mover localmente: se etiquetan y alertan.
            for f in findings:
                f.status = "reviewing"
                self.db.add(RemediationAction(
                    finding_id=f.id, action_type="tag",
                    details=json.dumps({"tags": tags, "note": "sin ruta local para cuarentena"}),
                    actor_username="system",
                ))
            return False
        try:
            dst = self.quarantine.move(scanned.local_path, self.repo.organization_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("Rollback de cuarentena para %s: %s", scanned.path, exc)
            for f in findings:
                self.db.add(RemediationAction(
                    finding_id=f.id, action_type="quarantine_failed",
                    details=json.dumps({"error": str(exc)}), actor_username="system",
                ))
            return False

        for f in findings:
            f.status = "quarantined"
            self.db.add(RemediationAction(
                finding_id=f.id, action_type="quarantine",
                details=json.dumps({"origin": scanned.path, "quarantine": dst, "tags": tags}),
                actor_username="system",
            ))
        record.scan_status = "quarantined"
        await self.db.flush()
        return True

    @staticmethod
    def _dedupe(merged: list[dict]) -> list[dict]:
        seen: set[tuple[str, str]] = set()
        out: list[dict] = []
        for h in merged:
            key = (h["data_type"], h["snippet"])
            if key in seen:
                continue
            seen.add(key)
            out.append(h)
        return out


async def run_scan(db: AsyncSession, repository_id: int) -> ScanRun:
    """Ejecuta el escaneo de un repositorio por id (uso interno/worker)."""
    repo = (await db.execute(
        select(Repository).where(Repository.id == repository_id)
    )).scalar_one_or_none()
    if repo is None:
        raise ValueError(f"Repositorio {repository_id} no encontrado")
    config = (await db.execute(
        select(RepositoryConfig).where(RepositoryConfig.repository_id == repository_id)
    )).scalar_one_or_none()
    if config is None:
        config = RepositoryConfig(repository_id=repository_id)
        db.add(config)
        await db.flush()
    return await ScanPipeline(db, repo, config).run()
