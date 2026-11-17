"""Cliente de integración con **n8n** (REQUISITO del proyecto).

Rol de n8n en la arquitectura
-----------------------------
n8n **no** ejecuta detección: orquesta los *flujos humanos y asíncronos* que el motor de
IA delega. Este cliente sólo dispara webhooks; toda la lógica vive dentro de n8n.

Workflows que DEBEN existir en n8n
----------------------------------
Todos se exponen como *Webhook nodes* con ruta relativa (la URL final añade ``/webhook``):

+----------------------------+--------------------------------------------------------------+-------------------------------------------+
| Workflow (nombre)          | Webhook (path)                                               | Entrada / Salida                          |
+============================+==============================================================+===========================================+
| ``DLP-IA · Training``      | ``POST {N8N_WEBHOOK_BASE}/dlp-ia/training``                  | JSON de entrenamiento → ``{job_id}``      |
| ``DLP-IA · Critical``      | ``POST {N8N_WEBHOOK_BASE}/dlp-ia/critical``                  | Hallazgo crítico → flujo de aprobación    |
| ``DLP-IA · Report``        | ``POST {N8N_WEBHOOK_BASE}/dlp-ia/report``                    | ``{report_type}`` → ``{download_url}``    |
| ``DLP-IA · Job Status``    | ``POST {N8N_WEBHOOK_BASE}/dlp-ia/job-status``                | ``{job_id}`` → ``{status, progress}``     |
+----------------------------+--------------------------------------------------------------+-------------------------------------------+

Cómo importarlos
----------------
1. En la UI de n8n: **Workflows → Import from File** (o *Import from URL*) y seleccionar
   los JSON exportados (p. ej. ``workflows/n8n/ia_*.json`` cuando existan).
2. Activar cada workflow (toggle **Active**) para que el webhook pase de
   ``/webhook-test/...`` a ``/webhook/...`` (producción).
3. Si n8n corre con API habilitada, exportar la **API Key** (Settings → n8n API) y
   definirla como ``N8N_API_KEY`` para que este cliente la envíe en ``X-N8N-API-KEY``.
4. Verificar con ``curl -X POST {N8N_WEBHOOK_BASE}/dlp-ia/job-status -d '{"job_id":"x"}'``.

Nota: ``N8N_BASIC_AUTH_*`` está obsoleto en versiones recientes; usar la API Key.
"""
from __future__ import annotations

import logging

import httpx

from config import settings
from integrations.resilience import CircuitBreaker, run_sync

logger = logging.getLogger(__name__)


class N8NClient:
    """Cliente HTTP para los webhooks de orquestación de n8n."""

    def __init__(self) -> None:
        # 3 fallos → 60 s de apertura (alineado con langflow_client y el backend).
        self._breaker = CircuitBreaker(settings.breaker_fail_threshold, settings.breaker_reset_after, name="n8n")

    # ------------------------------------------------------------------ interno
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if settings.n8n_api_key:
            # Cabecera exigida cuando el API de n8n está expuesto.
            headers["X-N8N-API-KEY"] = settings.n8n_api_key
        return headers

    async def _post(self, url: str, payload: dict) -> dict:
        if not self._breaker.allow():
            logger.warning("n8n: circuito abierto, webhook %s omitido", url)
            return {"ok": False, "queued": False, "error": "circuit_open"}
        try:
            async with httpx.AsyncClient(timeout=settings.n8n_timeout) as client:
                response = await client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                self._breaker.on_success()
                try:
                    data = response.json()
                except ValueError:
                    data = {"raw": response.text}
                return {"ok": True, "queued": True, "status_code": response.status_code, "data": data}
        except Exception as exc:  # noqa: BLE001 - se degrada de forma explícita
            self._breaker.on_failure()
            logger.error("n8n: fallo llamando a %s: %s", url, exc)
            return {"ok": False, "queued": False, "error": f"{type(exc).__name__}: {exc}"}

    # ----------------------------------------------------------- API pública async
    async def trigger_training(self, model_name: str, config: dict) -> dict:
        """Dispara el entrenamiento asíncrono (n8n lo ejecuta en segundo plano)."""
        payload = {
            "event": "training.requested",
            "model_name": model_name,
            "base_model_id": settings.base_models.get(model_name, model_name),
            "hyperparameters": config,
            "callback_url": f"{settings.dlp_backend_url}/api/v1/internal/ia/callback",
        }
        return await self._post(settings.webhook_training, payload)

    async def notify_critical_finding(self, finding: dict) -> dict:
        """Abre el flujo de aprobación en n8n ante un hallazgo crítico."""
        payload = {"event": "finding.critical", "finding": finding, "approval_required": True}
        return await self._post(settings.webhook_critical, payload)

    async def notify_training_completed(self, model_name: str, metrics: dict) -> dict:
        """Notifica a n8n que el entrenamiento de un modelo terminó, con sus métricas."""
        payload = {
            "event": "training.completed",
            "model_name": model_name,
            "metrics": metrics,
            "completed_at": metrics.get("completed_at"),
        }
        return await self._post(settings.webhook_training, payload)

    async def request_report(self, report_type: str, params: dict | None = None) -> dict:
        """Solicita a n8n la generación de un reporte (orquestado, posiblemente asíncrono)."""
        payload = {"event": "report.requested", "report_type": report_type, "params": params or {}}
        return await self._post(settings.webhook_report, payload)

    async def get_job_status(self, job_id: str) -> dict:
        """Consulta el estado de un job de entrenamiento/reporte (polling desde Streamlit)."""
        return await self._post(settings.webhook_job_status, {"job_id": job_id})

    # ------------------------------------------- API pública síncrona (Streamlit)
    def trigger_training_sync(self, model_name: str, config: dict) -> dict:
        return run_sync(self.trigger_training(model_name, config))

    def notify_critical_finding_sync(self, finding: dict) -> dict:
        return run_sync(self.notify_critical_finding(finding))

    def notify_training_completed_sync(self, model_name: str, metrics: dict) -> dict:
        return run_sync(self.notify_training_completed(model_name, metrics))

    def request_report_sync(self, report_type: str, params: dict | None = None) -> dict:
        return run_sync(self.request_report(report_type, params))

    def get_job_status_sync(self, job_id: str) -> dict:
        return run_sync(self.get_job_status(job_id))
