from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class N8NClient:
    """Cliente de n8n: orquestación de flujos con intervención humana.

    - Webhooks para disparar flujos (alertas, aprobaciones de remediación,
      reportes bajo demanda, orquestación de extracción de archivos/carpetas).
    - API REST autenticada con ``X-N8N-API-KEY`` para gestionar workflows.

    Compatible tanto con una instancia real de n8n como con el simulador
    ligero del proyecto (``app.integrations.sim.server``).
    """

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self.base = (base_url or settings.n8n_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.n8n_api_key

    @property
    def _auth_headers(self) -> dict[str, str]:
        return {"X-N8N-API-KEY": self.api_key} if self.api_key else {}

    async def ping(self) -> bool:
        async with httpx.AsyncClient(timeout=5) as c:
            try:
                r = await c.get(f"{self.base}/healthz")
                return r.status_code < 400
            except Exception:
                return False

    async def trigger_webhook(self, path: str, payload: dict[str, Any]) -> bool:
        """Dispara un flujo de n8n a través de un webhook."""
        url = f"{self.base}/webhook/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=10) as c:
            try:
                r = await c.post(url, json=payload)
                return r.status_code < 400
            except Exception as exc:  # noqa: BLE001
                logger.error("n8n webhook '%s' falló: %s", path, exc)
                return False

    async def list_workflows(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10, headers=self._auth_headers) as c:
            r = await c.get(f"{self.base}/api/v1/workflows")
            r.raise_for_status()
            data = r.json()
            return data.get("data", data) if isinstance(data, dict) else data

    async def create_workflow(self, definition: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10, headers=self._auth_headers) as c:
            r = await c.post(f"{self.base}/api/v1/workflows", json=definition)
            r.raise_for_status()
            return r.json()

    async def set_workflow_active(self, workflow_id: str, active: bool) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10, headers=self._auth_headers) as c:
            r = await c.patch(f"{self.base}/api/v1/workflows/{workflow_id}", json={"active": active})
            r.raise_for_status()
            return r.json()
