"""Cliente de integración con el **backend de DLP-lite** (REQUISITO del proyecto).

Dos direcciones de integración
------------------------------
1. **Push (este cliente)** — cuando el motor de IA detecta un hallazgo **crítico** en modo
   *inferencia manual* (pestaña Inferencia) o *promueve un modelo*, publica el evento en un
   endpoint interno del backend DLP-lite (protegido por ``X-Internal-Token``):

       POST {DLP_BACKEND_URL}{DLP_INGEST_PATH}   (por defecto /api/v1/internal/findings)

2. **Pull (lado DLP-lite)** — el backend de DLP-lite consume ``POST /detect`` **de este
   motor** (puerto 8502) cuando ``semantic_enabled=True``. El fragmento de código que el
   equipo de DLP-lite debe añadir a su backend se documenta en ``api/main.py``.

Nota: el endpoint de recepción (``DLP_INGEST_PATH``) es una propuesta de contrato; si el
backend aún no lo expone, ``notify_dlp_backend`` devolverá ``ok=False`` de forma explícita
(sin ocultar el motivo) y el resto del flujo continúa.
"""
from __future__ import annotations

import logging

import httpx

from config import settings
from integrations.resilience import CircuitBreaker, run_sync

logger = logging.getLogger(__name__)


class DLPBackendClient:
    """Cliente del backend DLP-lite (publicación de hallazgos y comprobación de salud)."""

    def __init__(self) -> None:
        self.base = settings.dlp_backend_url.rstrip("/")
        self._breaker = CircuitBreaker(settings.breaker_fail_threshold, settings.breaker_reset_after, name="dlp_backend")

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            # Autenticación interna compartida con el backend de DLP-lite.
            "X-Internal-Token": settings.internal_token,
        }

    async def notify_dlp_backend(self, finding: dict, *, origin: str = "motor_ia.manual") -> dict:
        """Publica un hallazgo crítico en el endpoint interno de DLP-lite."""
        if not self._breaker.allow():
            logger.warning("DLP-lite: circuito abierto, notificación omitida")
            return {"ok": False, "error": "circuit_open"}
        url = settings.dlp_ingest_url
        payload = {"origin": origin, "finding": finding, "source": "motor_ia"}
        try:
            async with httpx.AsyncClient(timeout=settings.dlp_timeout) as client:
                response = await client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                self._breaker.on_success()
                try:
                    data = response.json()
                except ValueError:
                    data = {"raw": response.text}
                return {"ok": True, "status_code": response.status_code, "data": data}
        except Exception as exc:  # noqa: BLE001
            self._breaker.on_failure()
            logger.error("DLP-lite: fallo notificando hallazgo en %s: %s", url, exc)
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    async def health(self) -> dict:
        """Consulta ``GET /api/v1/health/ready`` del backend DLP-lite."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base}/api/v1/health/ready", headers=self._headers())
                return {"ok": response.status_code < 400, "status_code": response.status_code, "data": response.json()}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    # --------------------------------------------------- API síncrona (Streamlit)
    def notify_dlp_backend_sync(self, finding: dict, *, origin: str = "motor_ia.manual") -> dict:
        return run_sync(self.notify_dlp_backend(finding, origin=origin))

    def health_sync(self) -> dict:
        return run_sync(self.health())
