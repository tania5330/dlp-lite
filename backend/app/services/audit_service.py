from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.utils.audit_context import get_audit_actor

GENESIS_HASH = "0" * 64

# Clave del advisory lock de PostgreSQL que serializa la anexión a la cadena.
# Evita que dos transacciones lean el mismo ``prev_hash`` y la bifurquen (fork).
_CHAIN_LOCK_KEY = 0x444C5001


class AuditService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _last_hash(self) -> str:
        row = (await self.db.execute(
            select(AuditLog.entry_hash).order_by(AuditLog.id.desc()).limit(1)
        )).scalar_one_or_none()
        return row or GENESIS_HASH

    async def _lock_and_last_hash(self) -> str:
        """Serializa la anexión y devuelve el último ``entry_hash``.

        Toma un advisory lock de transacción en PostgreSQL antes de leer el
        último eslabón, de modo que la pareja (leer-último, insertar) sea
        atómica frente a escrituras concurrentes. El lock se libera
        automáticamente al confirmar o revertir la transacción.
        """
        await self.db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _CHAIN_LOCK_KEY})
        return await self._last_hash()

    @staticmethod
    def _payload_from_row(row: AuditLog) -> dict:
        ts = row.created_at
        ts_iso = ts.replace(tzinfo=timezone.utc).isoformat() if ts.tzinfo is None else ts.isoformat()
        return {
            "user_id": row.user_id,
            "username": row.username,
            "module": row.module,
            "action": row.action,
            "method": row.method,
            "path": row.path,
            "query": row.query,
            "status_code": row.status_code,
            "ip": row.ip,
            "user_agent": row.user_agent,
            "request_id": row.request_id,
            "duration_ms": row.duration_ms,
            "error": row.error,
            "extra": row.extra or {},
            "ts": ts_iso,
        }

    @staticmethod
    def _compute_hash(prev_hash: str, payload: dict) -> str:
        canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
        return hashlib.sha256(f"{prev_hash}|{canonical}".encode("utf-8")).hexdigest()

    async def record(self, **kwargs) -> AuditLog:
        actor = get_audit_actor()
        # ``ts`` debe ser el mismo instante que ``created_at`` para que la
        # verificación del hash chain sea reproducible (tamper-evident).
        created_at = datetime.now(timezone.utc)
        payload = {
            "user_id": kwargs.get("user_id") or actor.user_id,
            "username": kwargs.get("username") or actor.username,
            "module": kwargs.get("module"),
            "action": kwargs.get("action"),
            "method": kwargs.get("method"),
            "path": kwargs.get("path"),
            "query": kwargs.get("query"),
            "status_code": kwargs.get("status_code"),
            "ip": kwargs.get("ip"),
            "user_agent": kwargs.get("user_agent"),
            "request_id": kwargs.get("request_id") or actor.request_id,
            "duration_ms": kwargs.get("duration_ms"),
            "error": kwargs.get("error"),
            "extra": kwargs.get("extra") or {},
            "ts": created_at.isoformat(),
        }
        prev_hash = await self._lock_and_last_hash()
        entry_hash = self._compute_hash(prev_hash, payload)
        log = AuditLog(
            user_id=payload["user_id"],
            username=payload["username"],
            module=payload["module"],
            action=payload["action"],
            method=payload["method"],
            path=payload["path"],
            query=payload["query"],
            status_code=payload["status_code"],
            ip=payload["ip"],
            user_agent=payload["user_agent"],
            request_id=payload["request_id"],
            duration_ms=payload["duration_ms"],
            error=payload["error"],
            extra=payload["extra"],
            prev_hash=prev_hash,
            entry_hash=entry_hash,
            created_at=created_at,
        )
        self.db.add(log)
        await self.db.flush()
        return log

    async def verify_chain(self, limit: int = 1000) -> tuple[bool, int | None]:
        stmt = select(AuditLog).order_by(AuditLog.id.asc()).limit(limit)
        prev = GENESIS_HASH
        for row in (await self.db.execute(stmt)).scalars():
            payload = self._payload_from_row(row)
            expected = self._compute_hash(prev, payload)
            if expected != row.entry_hash:
                return False, row.id
            prev = row.entry_hash
        return True, None
