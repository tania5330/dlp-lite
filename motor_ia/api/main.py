"""API interno (FastAPI) del motor de IA — puerto 8502.

Expone los endpoints que consume el backend de DLP-lite:

- ``POST /detect``  : recibe ``{text}`` y devuelve hallazgos en el esquema de DLP-lite
                      (``data_type/type``, ``category``, ``severity``, ``snippet``,
                      ``confidence``, ``source``).
- ``GET  /health``  : estado del motor local, LangFlow, n8n y backend de DLP-lite.
- ``GET  /models``  : modelos base disponibles y modelo activo.

Ejecución
---------
.. code-block:: bash

    uvicorn api.main:app --host 0.0.0.0 --port 8502

(o en paralelo a ``streamlit run app.py``; ver ``app.py`` para el patrón de hilo).

================================================================================
FRAGMENTO QUE EL EQUIPO DE DLP-lite DEBE AÑADIR A SU BACKEND
================================================================================
Añadir un cliente en ``backend/app/integrations/motor_ia_client.py``:

.. code-block:: python

    import httpx
    from app.core.config import settings

    class MotorIAClient:
        \"\"\"Cliente hacia el motor de IA (Streamlit/FastAPI, puerto 8502).\"\"\"

        def __init__(self) -> None:
            self.base = settings.motor_ia_url          # p. ej. http://motor-ia:8502
            self._fails = 0

        async def detect(self, text: str) -> list[dict]:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(f"{self.base}/detect", json={"text": text})
                r.raise_for_status()
                return r.json().get("findings", [])

Y en ``backend/app/services/detectors/semantic.py`` sustituir la llamada a LangFlow por
(conservando el *fallback* a regex y el circuit breaker):

.. code-block:: python

    async def _call_motor_ia(self, text: str) -> list[SemanticHit]:
        from app.integrations.motor_ia_client import MotorIAClient
        try:
            raw = await MotorIAClient().detect(text)
        except Exception:
            return []                      # el pipeline cae al fallback regex existente
        return [
            SemanticHit(
                data_type=item["data_type"], category=item["category"],
                severity=item["severity"], confidence=float(item["confidence"]),
                snippet=item["snippet"], source="motor_ia",
            )
            for item in raw
        ]

El *merger* del backend (``backend/app/services/detectors/merger.py``) ya deduplica por
``(data_type, snippet)``, por lo que los hallazgos del motor de IA se fusionan con los de
regex sin cambios adicionales.
================================================================================
"""
from __future__ import annotations

import logging

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, Field

from config import settings
from detector_service import get_detector
from integrations.dlp_backend_client import DLPBackendClient
from integrations.langflow_client import LangFlowClient, LangFlowUnavailable
from integrations.n8n_client import N8NClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("motor_ia.api")

app = FastAPI(title="DLP-lite · Motor de IA", version="2.0.0")


# --------------------------------------------------------------------- modelos
class DetectRequest(BaseModel):
    text: str = Field(..., description="Texto a analizar en busca de información sensible.")
    threshold: float | None = Field(default=None, description="Umbral de confianza (opcional).")


class FindingOut(BaseModel):
    type: str
    data_type: str
    category: str
    severity: str
    snippet: str
    confidence: float
    source: str


class DetectResponse(BaseModel):
    findings: list[FindingOut]
    count: int
    engine: str
    model: str


def _to_out(finding) -> FindingOut:
    return FindingOut(
        type=finding.data_type,
        data_type=finding.data_type,
        category=finding.category,
        severity=finding.severity,
        snippet=finding.snippet,
        confidence=finding.confidence,
        source=finding.source,
    )


# --------------------------------------------------------------------- endpoints
@app.post("/detect", response_model=DetectResponse)
async def detect(payload: DetectRequest, background: BackgroundTasks) -> DetectResponse:
    """Analiza el texto: LangFlow (semántico) con fallback al modelo local."""
    text = payload.text or ""
    if not text.strip():
        return DetectResponse(findings=[], count=0, engine="none", model=get_detector().active_model)

    detector = get_detector()
    try:
        findings = await LangFlowClient().run_flow(text)
        engine = "langflow"
    except LangFlowUnavailable:
        # Fallback explícito al modelo local entrenado.
        findings = detector.predict(text, threshold=payload.threshold)
        engine = "local_model"

    # Filtro de umbral opcional aplicado en el borde del API.
    if payload.threshold is not None:
        findings = [f for f in findings if f.confidence >= payload.threshold]

    # Hallazgos críticos → flujo de aprobación en n8n (no bloquea la respuesta).
    for finding in findings:
        if finding.severity == "critical":
            background.add_task(N8NClient().notify_critical_finding, finding.to_dict())

    out = [_to_out(f) for f in findings]
    return DetectResponse(findings=out, count=len(out), engine=engine, model=detector.active_model)


@app.get("/health")
async def health() -> dict:
    """Estado agregado de las dependencias del motor."""
    detector = get_detector()
    langflow = LangFlowClient()
    n8n = await N8NClient().get_job_status(settings.langflow_flow_id)  # sondeo ligero
    return {
        "status": "ok" if detector.is_ready() else "degraded",
        "local_model": detector.status(),
        "langflow": {"reachable": await langflow.ping(), "circuit_open": langflow.is_open},
        "n8n": {"reachable": n8n.get("ok", False)},
        "dlp_backend": await DLPBackendClient().health(),
        "config": {
            "langflow_url": settings.langflow_url,
            "langflow_flow_id": settings.langflow_flow_id,
            "n8n_webhook_base": settings.n8n_webhook_base,
            "dlp_backend_url": settings.dlp_backend_url,
        },
    }


@app.get("/models")
async def models() -> dict:
    detector = get_detector()
    return {"available": settings.base_models, "active": detector.active_model, "ready": detector.is_ready()}
