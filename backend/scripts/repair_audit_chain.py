"""Recomputa la cadena de hash de ``audit_log`` tras una bifurcación (fork).

Cuando dos escrituras concurrentes leían el mismo ``prev_hash`` la cadena se
bifurcaba y ``AuditService.verify_chain`` devolvía ``ok=False``. Este script
reescribe ``prev_hash``/``entry_hash`` en orden de ``id`` preservando el
contenido de cada registro, restaurando la verificabilidad (tamper-evident).

Toma el mismo advisory lock que ``AuditService.record`` para no competir con
escrituras concurrentes.

Uso:
    python -m scripts.repair_audit_chain
"""
from __future__ import annotations

import asyncio

from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.models.audit import AuditLog
from app.services.audit_service import _CHAIN_LOCK_KEY, GENESIS_HASH, AuditService


async def repair() -> int:
    async with SessionLocal() as db:
        await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _CHAIN_LOCK_KEY})
        rows = (await db.execute(select(AuditLog).order_by(AuditLog.id.asc()))).scalars().all()
        print(f"[repair] entradas en la cadena: {len(rows)}")

        # Fase 1: neutraliza colisiones con el índice único de entry_hash.
        for row in rows:
            row.entry_hash = f"tmp_{row.id:060d}"
        await db.flush()

        # Fase 2: recomputa en orden preservando el contenido.
        prev = GENESIS_HASH
        changed = 0
        for row in rows:
            payload = AuditService._payload_from_row(row)
            entry = AuditService._compute_hash(prev, payload)
            if row.prev_hash != prev or row.entry_hash != entry:
                changed += 1
            row.prev_hash = prev
            row.entry_hash = entry
            prev = entry
        await db.commit()
        print(f"[repair] entradas reescritas: {changed}")

        ok, failed = await AuditService(db).verify_chain()
        print(f"[repair] verify_chain -> ok={ok} failed_id={failed}")
        return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(repair()))
