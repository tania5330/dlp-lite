"""Carga centralizada y **cacheada** de los JSON de resultados del motor de IA.

Regla del Prompt 2
------------------
Las pestañas de Streamlit **solo leen** los artefactos que escriben los scripts:

    train_all_models.py  ->  results/cv_results.json  (escrito fold a fold)
    evaluate_and_select.py -> results/model_metrics.json, model_comparison.json,
                              statistical_tests.json, external_eval_results.json
    populate_streamlit.py  -> results/selection_report.md, artifacts/*.json, figures

Ninguna pestaña dispara entrenamiento ni recalcula métricas en primer plano. Si un archivo
todavía no existe se devuelve ``None`` y la pestaña muestra el aviso :data:`NO_DATA_MSG`.

La caché se invalida con la fecha de modificación del archivo (``mtime``), de modo que al
reejecutar los scripts la UI se refresca sola sin ``rerun`` manual.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

_MOTOR_IA_ROOT = Path(__file__).resolve().parents[1]
if str(_MOTOR_IA_ROOT) not in sys.path:
    sys.path.insert(0, str(_MOTOR_IA_ROOT))

from pipeline import paths, results_io  # noqa: E402

NO_DATA_MSG = (
    "Aún no hay datos de entrenamiento. Ejecuta, en este orden: "
    "`python train_all_models.py --model A` (y B–E), `python evaluate_and_select.py` y "
    "`python populate_streamlit.py`."
)

MODEL_ORDER: tuple[str, ...] = ("OpenMed", "BETO", "BardsAI", "Hibrido-1", "Hibrido-2")
SUBTASK_BY_MODEL: dict[str, str] = {
    "OpenMed": "A", "BETO": "B", "BardsAI": "C", "Hibrido-1": "D", "Hibrido-2": "E",
}


# --------------------------------------------------------------------------- caché
def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


@st.cache_data(show_spinner=False)
def _load(name: str, mtime: float) -> Any:  # noqa: ARG001 - mtime sólo invalida la caché
    """Lee ``results/<name>``; ``mtime`` forma parte de la clave de caché."""
    return results_io.read_json(paths.result_path(name), None)


def load(name: str) -> Any:
    """Devuelve el JSON ``results/<name>`` o ``None`` si no existe (cacheado)."""
    return _load(name, _mtime(paths.result_path(name)))


# --------------------------------------------------------------- accesos por nombre
def load_eda() -> dict | None:
    return load(results_io.EDA_SUMMARY)


def load_cv() -> dict | None:
    return load(results_io.CV_RESULTS)


def load_metrics() -> dict | None:
    return load(results_io.MODEL_METRICS)


def load_comparison() -> dict | None:
    return load(results_io.MODEL_COMPARISON)


def load_stats() -> dict | None:
    return load(results_io.STATISTICAL_TESTS)


def load_external() -> dict | None:
    return load(results_io.EXTERNAL_EVAL)


def load_registry() -> dict | None:
    return load(results_io.MODEL_REGISTRY)


def load_training_status() -> dict | None:
    return load(results_io.TRAINING_STATUS)


def clear_cache() -> None:
    """Vacía la caché (útil tras lanzar un entrenamiento desde n8n)."""
    _load.clear()


# ----------------------------------------------------------------------- utilidades
def plot_path(name: str) -> Path:
    return paths.PLOTS_DIR / name


def table_path(name: str) -> Path:
    return paths.EXPORTS_DIR / name


def results_path(name: str) -> Path:
    return paths.RESULTS_DIR / name


def show_figure(name: str, caption: str = "", width: int | None = None) -> bool:
    """Muestra una figura de ``results/plots/`` si existe. Devuelve si se mostró."""
    path = plot_path(name)
    if not path.exists():
        return False
    st.image(str(path), caption=caption or None, use_container_width=True if width is None else False,
             width=width)
    return True


def cv_summary_block(summary: dict | None) -> dict:
    """Normaliza el bloque ``summary`` de CV a {mean, std, ci_lower, ci_upper, n}."""
    summary = summary or {}
    return {
        "mean": summary.get("mean"),
        "std": summary.get("std"),
        "ci_lower": summary.get("ci_lower"),
        "ci_upper": summary.get("ci_upper"),
        "n": summary.get("n"),
    }


def fmt(value: Any, digits: int = 4) -> str:
    """Formatea un número; ``—`` si es ``None``."""
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}"
    return str(value)


# ------------------------------------------------------------------ cajas guía
def interp_box(text: str) -> None:
    """Caja AZUL de interpretación: qué significan las cifras mostradas."""
    st.info(f"🔵 **Interpretación.** {text}")


def explain_box(text: str) -> None:
    """Caja AMARILLA de explicabilidad: cómo se obtuvo y qué límites tiene."""
    st.warning(f"🟡 **Explicabilidad.** {text}")


# ------------------------------------------------------- exportación de tablas
def to_excel_bytes(frame: pd.DataFrame, sheet_name: str = "datos") -> bytes:
    """Serializa un ``DataFrame`` a un libro Excel (.xlsx) en memoria."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name=sheet_name[:31] or "datos")
    return buffer.getvalue()


def to_excel_multi(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Serializa varios ``DataFrame`` como hojas de un único libro Excel."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, index=False, sheet_name=(name[:31] or "hoja"))
    return buffer.getvalue()


# ------------------------------------------------------- tarjetas de contenido
def interactive_figure(filename: str):
    """Figura Plotly interactiva equivalente al PNG ``filename`` (o ``None`` si no hay datos)."""
    from pipeline import interactive

    return interactive.build(filename)


def figure_card(filename: str, caption: str = "", interpretation: str | None = None,
                explainability: str | None = None, key: str | None = None) -> bool:
    """Muestra la figura de ``results/plots/`` con *hover* interactivo y descarga PNG 600 ppp.

    En pantalla se renderiza la versión **interactiva** (Plotly) cuando hay datos crudos; si no,
    se cae al PNG estático a 600 ppp. La descarga es **siempre** el PNG 600 ppp que genera
    :mod:`pipeline.plotting`, de modo que el artefacto del reporte no cambia.
    """
    path = plot_path(filename)
    figure = None
    try:
        figure = interactive_figure(filename)
    except Exception as exc:  # noqa: BLE001 - ante un fallo se usa el PNG estático
        st.caption(f"Versión interactiva no disponible ({exc}); se muestra el PNG 600 ppp.")

    if figure is None and not path.exists():
        st.caption(f"Figura no disponible todavía: `results/plots/{filename}`.")
        return False

    if figure is not None:
        st.plotly_chart(figure, use_container_width=True, theme=None,
                        config={"displaylogo": False, "responsive": True},
                        key=f"plotly_{filename}")
        if caption:
            st.caption(caption)
    else:
        st.image(str(path), caption=caption or None, use_container_width=True)

    if path.exists():
        st.download_button(
            "⬇️ Descargar figura (PNG · 600 ppp)", path.read_bytes(), file_name=filename,
            mime="image/png", key=key or f"png_{filename}", use_container_width=False,
        )
    if interpretation:
        interp_box(interpretation)
    if explainability:
        explain_box(explainability)
    return True


def table_card(frame: pd.DataFrame, filename: str, title: str | None = None,
               interpretation: str | None = None, explainability: str | None = None,
               key: str | None = None, column_config: dict | None = None,
               hide_index: bool = True, height: int | None = None) -> None:
    """Muestra una tabla con descarga Excel y cajas guía."""
    if title:
        st.markdown(f"**{title}**")
    kwargs: dict[str, Any] = {
        "use_container_width": True,
        "hide_index": hide_index,
        "column_config": column_config,
    }
    if height is not None:
        kwargs["height"] = height
    st.dataframe(frame, **kwargs)
    st.download_button(
        "⬇️ Descargar tabla (Excel)", to_excel_bytes(frame), file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=key or f"xlsx_{filename}",
    )
    if interpretation:
        interp_box(interpretation)
    if explainability:
        explain_box(explainability)
