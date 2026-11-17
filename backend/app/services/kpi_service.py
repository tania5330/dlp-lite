from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone

import redis.asyncio as redis
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.file import File
from app.models.finding import DataFinding

_redis_offline_until: float = 0


def _folder(path: str | None) -> str:
    """Devuelve la carpeta contenedora legible de una ruta."""
    if not path:
        return "(desconocido)"
    clean = path.replace("\\", "/").rstrip("/")
    if "/" not in clean:
        return clean
    return clean.rsplit("/", 1)[0]


class KPIService:
    CACHE_TTL = 300
    TREND_DAYS = 14

    def __init__(self, db: AsyncSession, cache: redis.Redis | None = None) -> None:
        self.db = db
        self._r = cache

    async def _get_redis(self) -> redis.Redis | None:
        global _redis_offline_until
        now = time.monotonic()
        if now < _redis_offline_until:
            return None
        if self._r is None:
            self._r = redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )
        return self._r

    async def summary(self, org_id: int) -> dict:
        global _redis_offline_until
        key = f"kpi:summary:{org_id}"
        r = await self._get_redis()
        if r is not None:
            try:
                cached = await r.get(key)
                if cached:
                    return json.loads(cached)
            except Exception:
                _redis_offline_until = time.monotonic() + 30

        scoped = select(DataFinding).join(File, DataFinding.file_id == File.id).where(
            File.organization_id == org_id
        )

        total_files = (await self.db.execute(
            select(func.count(File.id)).where(File.organization_id == org_id)
        )).scalar_one()

        quarantined_files = (await self.db.execute(
            select(func.count(File.id)).where(
                File.organization_id == org_id, File.scan_status == "quarantined"
            )
        )).scalar_one()

        total_findings = (await self.db.execute(
            select(func.count()).select_from(scoped.subquery())
        )).scalar_one()

        async def _group(col):
            q = (
                select(col, func.count(DataFinding.id))
                .join(File, DataFinding.file_id == File.id)
                .where(File.organization_id == org_id)
                .group_by(col)
            )
            return dict((await self.db.execute(q)).all())

        by_severity = await _group(DataFinding.severity)
        by_type = await _group(DataFinding.data_type)
        by_category = await _group(DataFinding.category)
        by_status = await _group(DataFinding.status)

        mttr = (await self.db.execute(text("""
            SELECT AVG(EXTRACT(EPOCH FROM (ra.created_at - df.detected_at)))/3600.0
            FROM remediation_actions ra
            JOIN data_findings df ON df.id = ra.finding_id
            JOIN files f ON f.id = df.file_id
            WHERE f.organization_id = :org AND ra.action_type = 'quarantine'
        """), {"org": org_id})).scalar_one()

        # Ubicaciones con más hallazgos (rutas de archivo).
        loc_rows = (await self.db.execute(
            select(File.path, func.count(DataFinding.id).label("n"))
            .join(DataFinding, DataFinding.file_id == File.id)
            .where(File.organization_id == org_id)
            .group_by(File.path)
            .order_by(func.count(DataFinding.id).desc())
            .limit(10)
        )).all()
        by_location: dict[str, int] = {}
        for path, n in loc_rows:
            folder = _folder(path)
            by_location[folder] = by_location.get(folder, 0) + n

        # Tendencias diarias de los últimos N días.
        since = datetime.now(timezone.utc) - timedelta(days=self.TREND_DAYS)
        trend_rows = (await self.db.execute(
            select(func.date_trunc("day", DataFinding.detected_at).label("d"), func.count(DataFinding.id))
            .join(File, DataFinding.file_id == File.id)
            .where(File.organization_id == org_id, DataFinding.detected_at >= since)
            .group_by("d")
            .order_by("d")
        )).all()
        counts_by_day = {d.date().isoformat(): int(n) for d, n in trend_rows if d is not None}
        trends: list[dict] = []
        for i in range(self.TREND_DAYS - 1, -1, -1):
            day = (datetime.now(timezone.utc) - timedelta(days=i)).date().isoformat()
            trends.append({"date": day, "count": counts_by_day.get(day, 0)})

        data = {
            "total_files": total_files,
            "quarantined_files": quarantined_files,
            "total_findings": total_findings,
            "open_findings": by_status.get("open", 0),
            "quarantined_findings": by_status.get("quarantined", 0),
            "dismissed_findings": by_status.get("dismissed", 0),
            "by_severity": by_severity,
            "by_type": by_type,
            "by_category": by_category,
            "by_status": by_status,
            "by_location": by_location,
            "mttr_hours": round(mttr, 2) if mttr else None,
            "trends": trends,
        }

        if r is not None and time.monotonic() >= _redis_offline_until:
            try:
                await r.set(key, json.dumps(data), ex=self.CACHE_TTL)
            except Exception:
                _redis_offline_until = time.monotonic() + 30

        return data
