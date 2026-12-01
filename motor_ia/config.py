"""Configuración central del motor de IA de DLP-lite.

Todos los valores se leen de variables de entorno (patrón 12-factor) con valores por
defecto aptos para desarrollo local. Este módulo NO depende de librerías externas
(solo de la stdlib) para poder importarse incluso antes de instalar el resto de
dependencias.

Servicios que se consumen desde aquí:
- n8n        -> orquestación de flujos humanos (entrenamiento, alertas, aprobaciones, reportes).
- LangFlow   -> examen semántico con LLM (POST /api/v1/run/{flow_id}).
- DLP-lite   -> backend FastAPI que consume POST /detect (puerto 8000).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(key: str, default: str) -> str:
    """Devuelve la variable de entorno o el default si no existe / está vacía."""
    value = os.getenv(key)
    return value if value not in (None, "") else default


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _env_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _env_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# Modelos base disponibles para fine-tuning de PII en español.
# El valor es el identificador en HuggingFace Hub.
BASE_MODELS: dict[str, str] = {
    "OpenMed": "OpenMed/OpenMed-NER-PII-Es-MedRoBERTa",
    "BardsAI": "BardsAI/ner-spanish-base",
    "BETO": "dccuchile/bert-base-spanish-wwm-uncased",
}


@dataclass(frozen=True)
class Settings:
    # ---------------------------------------------------------------- puertos
    streamlit_port: int = _env_int("STREAMLIT_PORT", 8501)
    fastapi_port: int = _env_int("FASTAPI_PORT", 8502)
    fastapi_host: str = _env("FASTAPI_HOST", "0.0.0.0")

    # ------------------------------------------------------------------- n8n
    # Base de webhooks de n8n. Nótese que n8n expone los webhooks en /webhook/<path>
    # (producción) y /webhook-test/<path> (modo test/prueba manual).
    n8n_webhook_base: str = _env("N8N_WEBHOOK_BASE", "http://localhost:5678/webhook")
    n8n_api_key: str = _env("N8N_API_KEY", "")
    n8n_timeout: float = _env_float("N8N_TIMEOUT", 10.0)

    # -------------------------------------------------------------- LangFlow
    langflow_url: str = _env("LANGFLOW_URL", "http://localhost:7860")
    # El flow_id DEBE ser el UUID real del flow importado (no el nombre). Ver docstring
    # de integrations/langflow_client.py.
    langflow_flow_id: str = _env("LANGFLOW_FLOW_ID", "dlp_pii_classifier")
    langflow_api_key: str = _env("LANGFLOW_API_KEY", "")
    langflow_timeout: float = _env_float("LANGFLOW_TIMEOUT", 30.0)

    # ------------------------------------------------------------- DLP-lite
    dlp_backend_url: str = _env("DLP_BACKEND_URL", "http://localhost:8000")
    # Endpoint interno de DLP-lite donde se publican hallazgos críticos hallados en
    # modo inferencia manual. Debe estar protegido por X-Internal-Token.
    dlp_ingest_path: str = _env("DLP_INGEST_PATH", "/api/v1/internal/findings")
    # Acepta DLP_INTERNAL_TOKEN (nombre usado por el backend y por el Environment
    # Group de Render) con fallback a INTERNAL_TOKEN por compatibilidad con .env local.
    internal_token: str = _env("DLP_INTERNAL_TOKEN", "") or _env("INTERNAL_TOKEN", "ChangeMe_Internal_Token_2025!")
    dlp_timeout: float = _env_float("DLP_TIMEOUT", 10.0)

    # ------------------------------------------------------------ motor IA
    active_model: str = _env("ACTIVE_MODEL", "OpenMed")
    models_dir: str = _env("MODELS_DIR", "models")
    datasets_dir: str = _env("DATASETS_DIR", "datasets")
    reports_dir: str = _env("REPORTS_DIR", "reports")
    confidence_threshold: float = _env_float("CONFIDENCE_THRESHOLD", 0.75)
    # Umbral del circuito de LangFlow: 3 fallos consecutivos -> apertura 60 s.
    breaker_fail_threshold: int = _env_int("BREAKER_FAIL_THRESHOLD", 3)
    breaker_reset_after: float = _env_float("BREAKER_RESET_AFTER", 60.0)

    # Rutas de artefactos de resultados (las escribe n8n / los scripts de entrenamiento).
    metrics_path: str = _env("METRICS_PATH", "artifacts/metrics.json")
    cv_results_path: str = _env("CV_RESULTS_PATH", "artifacts/cv_results.json")

    base_models: dict[str, str] = field(default_factory=lambda: dict(BASE_MODELS))

    # ------------------------------------------------------------- derivados
    @property
    def webhook_training(self) -> str:
        """Webhook n8n que dispara el entrenamiento asíncrono."""
        return f"{self.n8n_webhook_base}/dlp-ia/training"

    @property
    def webhook_critical(self) -> str:
        """Webhook n8n que abre el flujo de aprobación ante un hallazgo crítico."""
        return f"{self.n8n_webhook_base}/dlp-ia/critical"

    @property
    def webhook_report(self) -> str:
        """Webhook n8n que orquesta la generación de reportes."""
        return f"{self.n8n_webhook_base}/dlp-ia/report"

    @property
    def webhook_job_status(self) -> str:
        """Webhook n8n de consulta de estado de un job (polling desde Streamlit)."""
        return f"{self.n8n_webhook_base}/dlp-ia/job-status"

    @property
    def dlp_detect_endpoint(self) -> str:
        """Endpoint que el backend DLP-lite consume para detección semántica."""
        return f"http://{self.fastapi_host}:{self.fastapi_port}/detect"

    @property
    def dlp_ingest_url(self) -> str:
        return f"{self.dlp_backend_url}{self.dlp_ingest_path}"


settings = Settings()
