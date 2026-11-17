"""Pestaña **Inferencia**.

Flujo obligatorio (requisito del proyecto):

    texto → LangFlow (POST /api/v1/run/{flow_id}) → resultado → análisis mostrado
          → si LangFlow falla: fallback al modelo local (detector_service)
          → si el hallazgo es crítico: webhook a n8n (flujo de aprobación)

Además, en modo manual los hallazgos críticos se publican en el backend de DLP-lite
(``dlp_backend_client``), para que queden en su pista de auditoría.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from config import settings
from detector_service import Finding, get_detector
from integrations.dlp_backend_client import DLPBackendClient
from integrations.langflow_client import LangFlowClient, LangFlowUnavailable
from integrations.n8n_client import N8NClient
from tabs import _loaders as L

SEVERITY_ICON = {"low": "🟢", "medium": "🟡", "high": "🟠", "critical": "🔴", "info": "🔵"}


def _model_caption() -> None:
    """Muestra el modelo de producción real (según el registro) y su ruta."""
    registry = L.load_registry() or {}
    best = registry.get("best_model")
    entry = (registry.get("models") or {}).get(best) if best else None
    detector = get_detector()
    parts = [f"Modelo activo: **{detector.active_model}**", f"cargado: {detector.loaded_model or '—'}"]
    if entry:
        production_dir = entry.get("production_model_dir")
        parts.append(f"producción: `{production_dir}`")
        metrics = entry.get("metrics") or {}
        parts.append(f"F1-macro CV: {L.fmt(metrics.get('f1_macro'))}")
    else:
        parts.append("sin registro de producción (ejecuta `evaluate_and_select.py`)")
    st.caption(" · ".join(parts))



def _analyze(text: str) -> tuple[list[Finding], str]:
    """Ejecuta LangFlow y cae al modelo local si no está disponible. Devuelve (hits, motor)."""
    langflow = LangFlowClient()
    try:
        hits = langflow.run_flow_sync(text)
        return hits, "langflow"
    except LangFlowUnavailable as exc:
        st.warning(f"LangFlow no disponible ({exc}). Se usa el modelo local como fallback.")
        return get_detector().predict(text), "local_model"


def render() -> None:
    st.subheader("Inferencia · análisis de contenido en busca de PII")
    st.caption("El análisis se delega a LangFlow (examen semántico); si falla, se usa el modelo local entrenado.")
    _model_caption()

    text = st.text_area(
        "Contenido a analizar",
        height=200,
        placeholder="Pega aquí un fragmento de documento, email, extracto bancario…",
    )

    col_run, col_opts = st.columns([1, 3])
    with col_run:
        analyze = st.button("Analizar", type="primary", use_container_width=True)
    with col_opts:
        route_critical = st.checkbox("Enviar hallazgos críticos a n8n (aprobación)", value=True)

    if not analyze:
        st.info("Pega texto y pulsa «Analizar».")
        return
    if not text.strip():
        st.warning("El texto está vacío.")
        return

    with st.spinner("Analizando…"):
        findings, engine = _analyze(text)

    # --------------------------------------------------------------- resumen
    critical = [f for f in findings if f.severity == "critical"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Motor usado", engine)
    c2.metric("Hallazgos", len(findings))
    c3.metric("Críticos", len(critical))

    if not findings:
        st.success("No se han detectado datos sensibles.")
        return

    # --------------------------------------------------------------- detalle
    st.markdown("#### Hallazgos")
    table = pd.DataFrame([{
        "severidad": f"{SEVERITY_ICON.get(f.severity, '⚪')} {f.severity}",
        "tipo": f.data_type,
        "categoría": f.category,
        "confianza": round(f.confidence, 3),
        "extracto": f.snippet,
        "origen": f.source,
    } for f in findings])
    st.dataframe(table, use_container_width=True)

    with st.expander("Explicación y acciones"):
        for f in findings:
            st.markdown(
                f"**{SEVERITY_ICON.get(f.severity, '⚪')} {f.data_type}** ({f.category}, {f.severity}, "
                f"confianza={f.confidence:.2f}) · origen: `{f.source}`"
            )
            st.code(f.snippet or "(sin extracto)", language="text")

    # ----------------------------------------------------- acciones críticas
    if critical and route_critical:
        n8n = N8NClient()
        dlp = DLPBackendClient()
        for f in critical:
            n8n_result = n8n.notify_critical_finding_sync(f.to_dict())
            dlp_result = dlp.notify_dlp_backend_sync(f.to_dict(), origin="motor_ia.inference_manual")
            status = "n8n ✔" if n8n_result.get("ok") else f"n8n ✖ ({n8n_result.get('error')})"
            status += " · DLP-lite ✔" if dlp_result.get("ok") else f" · DLP-lite ✖ ({dlp_result.get('error')})"
            st.caption(f"Hallazgo crítico [{f.data_type}] → {status}")

    st.caption(
        "Config LangFlow: "
        f"`{settings.langflow_url}/api/v1/run/{settings.langflow_flow_id}` · "
        f"umbral de confianza: {settings.confidence_threshold}"
    )
