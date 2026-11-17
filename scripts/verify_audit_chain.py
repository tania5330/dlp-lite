#!/usr/bin/env python3
"""Verifica la integridad de la cadena de auditoría."""
from __future__ import annotations

import asyncio
import sys

from app.db.session import SessionLocal
from app.services.audit_service import AuditService


async def main() -> int:
    async with SessionLocal() as db:
        ok, failed_id = await AuditService(db).verify_chain()
        if ok:
            print("OK · cadena intacta")
            return 0
        print(f"ERROR · cadena rota en entry #{failed_id}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
