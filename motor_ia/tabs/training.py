"""Pestaña **Entrenamiento** · estado real, tiempos y disparo orquestado por n8n.

Fuente de datos (todo precargado, sin reentrenar)
------------------------------------------------
- ``results/training_status.json``: estado por modelo (``pending``/``running``/
  ``completed``/``failed``), folds completados, ``started_at``/``finished_at`` y mejor F1-macro.
- ``results/cv_results.json``: segundos por fold, ``n_trials`` y F1-macro por fold.
- Figuras a 600 DPI ``results/plots/training_duration.png`` y
  ``results/plots/training_timeline.png`` (las regenera ``populate_streamlit.py``).

Bloques
-------
1. **Panorama** — cuántos modelos terminaron, folds totales y tiempo agregado.
2. **Estado y tiempos** — tabla de auditoría con inicio/fin/duración y descarga Excel.
3. **Figuras** — duración por modelo y cronología real de los entrenamientos.
4. **Lanzar / re-lanzar** — Streamlit **no** entrena en primer plano: envía un webhook a n8n.
"""
from __future__ import annotations

import uuid
from datetime import datetime

import pandas as pd
import streamlit as st

from config import settings
from integrations.n8n_client import N8NClient
from tabs import _loaders as L

STATUS_ICON = {"pending": "⚪", "running": "🟡", "completed": "🟢", "failed": "🔴"}


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _duration_min(start: str | None, end: str | None) -> float | None:
    t0, t1 = _parse(start), _parse(end)
    if t0 is None or t1 is None:
        return None
    return (t1 - t0).total_seconds() / 60.0


# --------------------------------------------------------------------- bloques
def _render_panorama(models: dict, cv: dict) -> None:
    completed = [n for n in L.MODEL_ORDER if (models.get(n) or {}).get("status") == "completed"]
    folds_done = sum(int((models.get(n) or {}).get("folds_done") or 0) for n in L.MODEL_ORDER)
    pool = max((int((models.get(n) or {}).get("n_pool_documents") or 0) for n in L.MODEL_ORDER), default=0)
    total_min = 0.0
    for name in L.MODEL_ORDER:
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        total_min += sum(float(f.get("seconds") or 0.0) for f in folds) / 60.0
    trials = sum(
        int(f.get("n_trials") or 0)
        for name in L.MODEL_ORDER
        for f in (((cv.get("models") or {}).get(name) or {}).get("folds") or [])
    )

    st.markdown("#### Panorama del entrenamiento")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Modelos", f"{len(completed)}/{len(L.MODEL_ORDER)}", help="Entrenamientos finalizados")
    c2.metric("Folds externos completados", folds_done)
    c3.metric("Documentos en el pool CV", f"{pool:,}")
    c4.metric("Trials Optuna acumulados", trials)
    c5.metric("Tiempo total (folds)", f"{L.fmt(total_min, 1)} min")

    L.interp_box(
        f"Los **{len(completed)} modelos** completaron su validación cruzada anidada: "
        f"**{folds_done} folds externos** sobre un pool de **{pool:,} documentos** "
        "(train + validation de ai4privacy es, 85 % del corpus). El tiempo mostrado es la suma "
        "de los folds externos (no incluye los trials internos de Optuna)."
    )
    L.explain_box(
        "Cada fold entrena sobre ``outer_train`` y evalúa **una sola vez** sobre ``outer_val``; "
        "los hiperparámetros se eligen con Optuna en folds internos que nunca ven ``outer_val``. "
        "El test reservado (15 %) no participa aquí. Las cifras provienen de "
        "``training_status.json`` y ``cv_results.json``."
    )


def _render_status(models: dict, cv: dict) -> pd.DataFrame:
    st.markdown("#### Estado y tiempos por modelo")
    rows = []
    for name in L.MODEL_ORDER:
        block = models.get(name) or {}
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        trials = [int(f.get("n_trials") or 0) for f in folds]
        rows.append({
            "modelo": f"{STATUS_ICON.get(block.get('status'), '⚪')} {name}",
            "sub-tarea": L.SUBTASK_BY_MODEL.get(name, "—"),
            "estado": block.get("status", "pending"),
            "inicio": (block.get("started_at") or "—")[:19].replace("T", " "),
            "fin": (block.get("finished_at") or "—")[:19].replace("T", " "),
            "duración (min)": _duration_min(block.get("started_at"), block.get("finished_at")),
            "folds": f"{block.get('folds_done', 0)}/{block.get('folds_total', 0)}",
            "trials/fold": (sum(trials) / len(trials)) if trials else None,
            "mejor F1-macro": block.get("best_f1_macro"),
        })
    frame = pd.DataFrame(rows)
    L.table_card(
        frame, "training_estado.xlsx", title="Auditoría de ejecución (marcas temporales UTC)",
        column_config={
            "duración (min)": st.column_config.NumberColumn("duración (min)", format="%.1f"),
            "trials/fold": st.column_config.NumberColumn("trials/fold", format="%.1f"),
            "mejor F1-macro": st.column_config.NumberColumn("mejor F1-macro", format="%.6f"),
        },
        interpretation=(
            "La columna **duración** confirma que hubo una ejecución real por modelo (inicio y fin "
            "distintos). **trials/fold** refleja cuántas configuraciones exploró Optuna. "
            "**mejor F1-macro** es el mejor valor por fold externo."
        ),
        explainability=(
            "Las marcas temporales son UTC y las escribe ``train_all_models.py`` al abrir y cerrar "
            "cada sub-tarea. Un estado ``completed`` exige que todos los folds estén en "
            "``cv_results.json`` y que exista el artefacto ``checkpoints/<modelo>/full``."
        ),
    )
    return frame


def _render_figures() -> None:
    st.markdown("#### Figuras de entrenamiento (600 ppp)")
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card(
            "training_duration.png", "Tiempo de entrenamiento por modelo (600 ppp)",
            interpretation=(
                "Los modelos híbridos y BardsAI (XLM-R) tardan más porque entrenan cabezas "
                "grandes sobre textos largos; OpenMed y BETO son los más rápidos."
            ),
            explainability=(
                "Suma de ``seconds`` de todos los folds externos de cada modelo. No incluye el "
                "coste de los trials de Optuna ni el reentrenamiento final sobre el pool."
            ),
        )
    with col_b:
        L.figure_card(
            "training_timeline.png", "Cronología real de los entrenamientos (600 ppp)",
            interpretation=(
                "Muestra cuándo empezó y terminó cada sub-tarea. Permite reconstruir el orden real "
                "de ejecución (A → B → C → D → E) y detectar solapamientos."
            ),
            explainability=(
                "Diagrama de Gantt con ``started_at``/``finished_at`` de "
                "``training_status.json``; el eje X son horas desde el primer entrenamiento."
            ),
        )


def _render_launch() -> None:
    st.markdown("#### Lanzar / re-lanzar una sub-tarea")
    st.caption(
        "Streamlit no entrena en primer plano: envía un webhook a **n8n**, que ejecuta el script "
        "real en segundo plano. Los hiperparámetros del espacio Optuna se detallan en la pestaña "
        "**Hiperparámetros**."
    )
    n8n = N8NClient()
    col_model, col_run = st.columns([2, 1])
    with col_model:
        model_name = st.selectbox(
            "Modelo a entrenar", list(L.MODEL_ORDER),
            format_func=lambda m: f"{L.SUBTASK_BY_MODEL.get(m, '?')} · {m}",
        )
        cli_cmd = f"python train_all_models.py --model {L.SUBTASK_BY_MODEL.get(model_name, model_name)}"
        st.code(cli_cmd, language="text")
    with col_run:
        run_name = st.text_input("Nombre del run", value=f"run-{uuid.uuid4().hex[:6]}")
        n_trials = st.number_input("Trials Optuna", min_value=1, max_value=100, value=20)

    payload = {
        "model_name": model_name,
        "subtask": L.SUBTASK_BY_MODEL.get(model_name),
        "command": cli_cmd,
        "run_name": run_name,
        "n_trials": int(n_trials),
    }
    with st.expander("Payload de entrenamiento (JSON que recibe n8n)"):
        st.json(payload)

    col_btn, col_status = st.columns([1, 2])
    with col_btn:
        if st.button("Enviar entrenamiento a n8n", type="primary", use_container_width=True):
            result = n8n.trigger_training_sync(model_name, payload)
            if result.get("ok"):
                job_id = (result.get("data") or {}).get("job_id", run_name)
                st.session_state["training_job_id"] = job_id
                st.session_state["training_model"] = model_name
                st.success(f"Entrenamiento enviado a n8n. job_id={job_id}")
            else:
                st.error(f"n8n no aceptó el webhook: {result.get('error')}")

    with col_status:
        job_id = st.session_state.get("training_job_id")
        if job_id:
            st.markdown(f"**Job activo:** `{job_id}`")
            if st.button("Consultar estado del job"):
                st.session_state["training_status"] = n8n.get_job_status_sync(job_id)
            status = st.session_state.get("training_status")
            if status:
                data = status.get("data", {}) if status.get("ok") else status
                st.progress(min(float(data.get("progress", 0.0)), 1.0))
                st.json(data)
        else:
            st.info("Sin entrenamientos en curso.")

    st.caption(
        "Workflow n8n requerido: **DLP-IA · Training** — webhook "
        f"`POST {settings.webhook_training}` → ejecuta `train_all_models.py --model <sub-tarea>` "
        "→ devuelve `{'job_id'}`."
    )


def render() -> None:
    st.subheader("Entrenamiento · Fine-tuning de detección de PII (español)")

    status = L.load_training_status()
    cv = L.load_cv() or {}
    models = (status or {}).get("models") or {}
    if not models:
        st.warning(L.NO_DATA_MSG)
        return

    st.caption(
        f"actualizado_at: {(status or {}).get('updated_at', '—')} · "
        f"folds externos/Internos: {cv.get('n_outer_folds', '—')}×{cv.get('n_inner_folds', '—')} · "
        f"semilla {cv.get('seed', 42)}"
    )
    if st.button("Refrescar datos (vaciar caché)"):
        L.clear_cache()
        st.rerun()

    if any((models.get(n) or {}).get("status") == "running" for n in L.MODEL_ORDER):
        running = [n for n in L.MODEL_ORDER if (models.get(n) or {}).get("status") == "running"]
        st.info(f"Entrenando ahora: {', '.join(running)}")

    _render_panorama(models, cv)
    st.divider()
    _render_status(models, cv)
    st.divider()
    _render_figures()
    st.divider()
    _render_launch()
