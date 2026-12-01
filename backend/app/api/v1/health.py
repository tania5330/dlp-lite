from __future__ import annotations

import asyncio
import importlib.util

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.integrations.langflow_client import LangFlowClient
from app.integrations.n8n_client import N8NClient
from app.integrations.vault_client import VaultClient
from app.services.extractors.pdf_ocr import native_ocr_available

router = APIRouter(tags=["health"])


async def _safe(coro, timeout: float = 1.5) -> bool:
    """Ejecuta un chequeo con timeout acotado; nunca propaga excepciones."""
    try:
        return bool(await asyncio.wait_for(coro, timeout=timeout))
    except Exception:
        return False


@router.get("/health/live")
async def live():
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    checks: dict[str, bool] = {}

    try:
        await db.execute(text("SELECT 1"))
        checks["postgres"] = True
    except Exception:
        checks["postgres"] = False

    checks["redis"] = await _safe(VaultClient.ping_redis())
    checks["n8n"] = await _safe(N8NClient(settings.n8n_url).ping())
    checks["langflow"] = await _safe(LangFlowClient().ping())

    # Capacidades nativas: OCR (Tesseract + poppler) y escaneo SMB por URL.
    checks["ocr"] = native_ocr_available()
    checks["smb"] = importlib.util.find_spec("smbclient") is not None

    required = {"postgres"}
    # Dependencias opcionales (Redis/n8n/LangFlow/OCR/SMB) degradan pero no bloquean readiness.
    ready_ok = all(checks.get(k, False) for k in required)
    return {
        "status": "ok" if ready_ok and all(checks.values()) else "degraded",
        "checks": checks,
    }
