"""Motor de IA de DLP-lite · Entry point de Streamlit (puerto 8501).

Diagrama de flujo textual
=========================

::

    ┌──────────────────────────────────────────────────────────────────────────┐
    │                     MOTOR DE IA (Streamlit · 8501)                        │
    │  Pestañas: EDA · Entrenamiento · Hiperparámetros · Selección ·            │
    │            Validación cruzada · Estadísticas · Reportes · Inferencia      │
    └───────────────┬───────────────────┬───────────────────────┬──────────────┘
                    │                   │                       │
        webhooks    │        inferencia │            hallazgo   │ crítico / promoción
                    ▼                   ▼                       ▼
        ┌───────────────────┐  ┌────────────────────┐  ┌────────────────────────┐
        │        n8n        │  │      LangFlow      │  │  DLP-lite backend      │
        │  (orquestación    │  │  POST /api/v1/run/ │  │  POST /api/v1/internal/│
        │   de flujos       │  │  {flow_id}         │  │  findings              │
        │   humanos)        │  │  (examen semántico │  │  (X-Internal-Token)    │
        │                   │  │   con LLM)         │  │                        │
        │  · training       │  └─────────┬──────────┘  └────────────────────────┘
        │  · critical       │            │ fallback si falla
        │  · report         │            ▼
        │  · job-status     │  ┌────────────────────┐
        └───────────────────┘  │ modelo local       │
                               │ (detector_service) │
                               └────────────────────┘

    FastAPI interno del motor (8502):
        POST /detect   ◄──── consumido por DLP-lite backend cuando semantic_enabled=True
        GET  /health

Modelo de ejecución
===================
- El modelo se carga UNA sola vez con ``@st.cache_resource`` (evita recargas en cada
  re-ejecución de Streamlit).
- El API interno (FastAPI, 8502) corre como proceso aparte con ``uvicorn``. Si se desea
  un único proceso, exportar ``MOTOR_IA_EMBED_API=1`` para levantarlo en un hilo.
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import streamlit as st

# ------------------------------------------------------------------ bootstrap rutas
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from config import settings  # noqa: E402
from detector_service import get_detector  # noqa: E402
from integrations.dlp_backend_client import DLPBackendClient  # noqa: E402
from integrations.langflow_client import LangFlowClient  # noqa: E402
from integrations.n8n_client import N8NClient  # noqa: E402
from tabs import (  # noqa: E402
    cross_validation,
    eda,
    hyperparameters,
    inference,
    model_selection,
    reports,
    statistics,
    training,
)

st.set_page_config(page_title="DLP-lite · Motor de IA", page_icon="🛡️", layout="wide")


# --------------------------------------------------------------- caché de recursos
@st.cache_resource(show_spinner="Cargando modelo (una sola vez)…")
def load_detector():
    """Carga el modelo una única vez por proceso y lo comparte entre re-ejecuciones."""
    detector = get_detector()
    detector.ensure_loaded()
    return detector


def _start_api_thread() -> None:
    """Levanta el FastAPI interno (8502) en un hilo (opcional, MOTOR_IA_EMBED_API=1)."""
    import uvicorn

    from api.main import app as api_app

    def _serve() -> None:
        uvicorn.run(api_app, host=settings.fastapi_host, port=settings.fastapi_port, log_level="info")

    threading.Thread(target=_serve, daemon=True, name="motor-ia-api").start()


def _sidebar() -> None:
    with st.sidebar:
        st.header("🛡️ Motor de IA · DLP-lite")
        st.caption("Interfaz del motor de detección de PII en español.")

        st.markdown("### Estado de servicios")
        if st.button("Comprobar servicios", use_container_width=True):
            st.session_state["health"] = {
                "langflow": LangFlowClient().ping_sync(),
                "n8n": N8NClient().get_job_status_sync("ping").get("ok", False),
                "dlp_backend": DLPBackendClient().health_sync().get("ok", False),
            }
        health = st.session_state.get("health")
        if health:
            st.write(f"{'🟢' if health['langflow'] else '🔴'} LangFlow")
            st.write(f"{'🟢' if health['n8n'] else '🔴'} n8n")
            st.write(f"{'🟢' if health['dlp_backend'] else '🔴'} DLP-lite backend")

        st.divider()
        st.markdown("### Configuración")
        st.code(
            f"streamlit   : {settings.streamlit_port}\n"
            f"fastapi     : {settings.fastapi_port}\n"
            f"langflow    : {settings.langflow_url}\n"
            f"n8n webhooks: {settings.n8n_webhook_base}\n"
            f"dlp backend : {settings.dlp_backend_url}\n"
            f"modelo      : {st.session_state.get('active_model_label', settings.active_model)}",
            language="text",
        )
        st.caption("Ejecuta el API interno: `uvicorn api.main:app --port 8502`")


def main() -> None:
    _sidebar()

    detector = load_detector()
    st.session_state["active_model_label"] = detector.active_model

    st.title("Motor de IA · Detección de PII en español")
    st.caption(
        "Streamlit → n8n (webhooks) · LangFlow (inferencia semántica) · "
        "DLP-lite backend (POST /detect en el puerto 8502)."
    )
    if not detector.is_ready():
        st.warning(
            "El modelo local no está cargado "
            f"({detector.load_error}). La pestaña Inferencia usará LangFlow y, si falla, "
            "un fallback heurístico explícito."
        )

    tab_eda, tab_train, tab_hyper, tab_model, tab_cv, tab_stats, tab_reports, tab_infer = st.tabs(
        ["EDA", "Entrenamiento", "Hiperparámetros", "Selección de modelo", "Validación cruzada",
         "Estadísticas", "Reportes", "Inferencia"]
    )
    with tab_eda:
        eda.render()
    with tab_train:
        training.render()
    with tab_hyper:
        hyperparameters.render()
    with tab_model:
        model_selection.render()
    with tab_cv:
        cross_validation.render()
    with tab_stats:
        statistics.render()
    with tab_reports:
        reports.render()
    with tab_infer:
        inference.render()


if __name__ == "__main__":
    if os.getenv("MOTOR_IA_EMBED_API", "0").strip().lower() in {"1", "true", "yes", "on"}:
        _start_api_thread()
    main()
