"""Pestaña **Hiperparámetros** · espacio de búsqueda Optuna y valores elegidos.

Fuente de datos (precargada)
----------------------------
- ``results/model_metrics.json`` → ``best_hyperparameters`` por modelo.
- ``results/cv_results.json`` → ``best_params``, ``n_trials`` e ``inner_f1_macro_mean`` por fold.
- Figuras a 600 DPI ``results/plots/hyperparameter_panels.png`` y
  ``results/plots/hyperparameter_heatmap.png``.

El espacio de búsqueda se define en :func:`pipeline.nested_cv.suggest_hp` y se replica aquí de
forma **declarativa** (solo lectura) para documentar los rangos reales usados por Optuna.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from tabs import _loaders as L

# Espacio de búsqueda real de pipeline/nested_cv.py::suggest_hp
SEARCH_SPACE = [
    {"hiperparámetro": "learning_rate", "tipo": "float (log)", "rango": "[1e-5, 5e-5]"},
    {"hiperparámetro": "batch_size", "tipo": "categórico", "rango": "{8, 16, 32}"},
    {"hiperparámetro": "epochs", "tipo": "entero", "rango": "[3, 10]"},
    {"hiperparámetro": "warmup_ratio", "tipo": "float", "rango": "[0.0, 0.2]"},
    {"hiperparámetro": "weight_decay", "tipo": "float", "rango": "[0.0, 0.1]"},
]


def _best_hp_frame(metrics: dict) -> pd.DataFrame:
    rows = []
    for name in L.MODEL_ORDER:
        entry = (metrics.get("models") or {}).get(name) or {}
        hp = entry.get("best_hyperparameters") or {}
        if not hp:
            continue
        cv = entry.get("cv") or {}
        rows.append({
            "modelo": name,
            "tipo": entry.get("kind"),
            "learning_rate": hp.get("learning_rate"),
            "batch_size": hp.get("batch_size"),
            "epochs": hp.get("epochs"),
            "warmup_ratio": hp.get("warmup_ratio"),
            "weight_decay": hp.get("weight_decay"),
            "F1-macro CV": (cv.get("f1_macro") or {}).get("mean"),
        })
    return pd.DataFrame(rows)


def _fold_hp_frame(cv: dict) -> pd.DataFrame:
    rows = []
    for name in L.MODEL_ORDER:
        for fold in (((cv.get("models") or {}).get(name) or {}).get("folds") or []):
            params = fold.get("best_params") or {}
            rows.append({
                "modelo": name,
                "fold": fold.get("fold"),
                "learning_rate": params.get("learning_rate"),
                "batch_size": params.get("batch_size"),
                "epochs": params.get("epochs"),
                "warmup_ratio": params.get("warmup_ratio"),
                "weight_decay": params.get("weight_decay"),
                "trials": fold.get("n_trials"),
                "F1-macro interno": fold.get("inner_f1_macro_mean"),
            })
    return pd.DataFrame(rows)


def _render_espacio() -> None:
    st.markdown("#### Espacio de búsqueda (Optuna · ``suggest_hp``)")
    L.table_card(
        pd.DataFrame(SEARCH_SPACE), "hiperparametros_espacio.xlsx",
        title="Rangos reales explorados por modelo y fold",
        interpretation=(
            "El objetivo de Optuna es **maximizar el F1-macro medio** en los folds internos. El "
            "learning rate usa escala logarítmica porque abarca dos órdenes de magnitud."
        ),
        explainability=(
            "Definido en ``pipeline/nested_cv.py::suggest_hp``. El estudio se persiste en "
            "``optuna_studies/<modelo>.db`` (SQLite), de modo que reejecutar continúa desde el "
            "último trial. En la ejecución de viabilidad (CPU) el presupuesto fue "
            "``--trials 1 --outer 2 --inner 2 --epochs-cap 1``."
        ),
    )


def _render_best(metrics: dict) -> None:
    st.markdown("#### Mejores hiperparámetros por modelo")
    frame = _best_hp_frame(metrics)
    if frame.empty:
        st.caption("Sin hiperparámetros registrados todavía.")
        return
    L.table_card(
        frame, "hiperparametros_mejores.xlsx",
        title="Configuración ganadora de cada modelo (F1-macro de CV como referencia)",
        column_config={
            "learning_rate": st.column_config.NumberColumn("learning_rate", format="%.3e"),
            "batch_size": st.column_config.NumberColumn("batch_size", format="%d"),
            "epochs": st.column_config.NumberColumn("epochs", format="%d"),
            "warmup_ratio": st.column_config.NumberColumn("warmup_ratio", format="%.4f"),
            "weight_decay": st.column_config.NumberColumn("weight_decay", format="%.4f"),
            "F1-macro CV": st.column_config.NumberColumn("F1-macro CV", format="%.6f"),
        },
        interpretation=(
            "Comparando por filas se ve que los modelos con mejor F1 (híbridos) eligen "
            "**batch_size 8/32** y **weight_decay** moderado; los neuronales puros quedan cerca "
            "del límite inferior de learning rate."
        ),
        explainability=(
            "Los valores provienen de ``model_metrics.json`` → ``best_hyperparameters``, es decir "
            "el ``best_params`` del último fold de la CV anidada. ``epochs`` aparece saturado en 1 "
            "porque la ejecución de viabilidad aplicó ``epochs_cap=1`` (restricción de CPU/disco)."
        ),
    )


def _render_fold_hp(cv: dict) -> None:
    st.markdown("#### Hiperparámetros elegidos fold a fold (variabilidad)")
    frame = _fold_hp_frame(cv)
    if frame.empty:
        st.caption("Sin folds con hiperparámetros registrados.")
        return
    L.table_card(
        frame, "hiperparametros_por_fold.xlsx",
        title="Best params de Optuna en cada fold externo",
        column_config={
            "learning_rate": st.column_config.NumberColumn("learning_rate", format="%.3e"),
            "warmup_ratio": st.column_config.NumberColumn("warmup_ratio", format="%.4f"),
            "weight_decay": st.column_config.NumberColumn("weight_decay", format="%.4f"),
            "F1-macro interno": st.column_config.NumberColumn("F1-macro interno", format="%.6f"),
        },
        interpretation=(
            "La dispersión de los valores entre folds mide la **estabilidad** de la búsqueda: "
            "rangos amplios indican que la superficie de F1 es plana o ruidosa y que los "
            "hiperparámetros no son fáciles de identificar con pocos trials."
        ),
        explainability=(
            "Cada fila es un ``best_params`` del fold, con su ``n_trials`` efectivo y la media de "
            "F1-macro de los folds internos (``inner_f1_macro_mean``) que Optuna optimizó."
        ),
    )


def _render_figures() -> None:
    st.markdown("#### Visualizaciones (600 ppp)")
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card(
            "hyperparameter_panels.png", "Mejores hiperparámetros por modelo (600 ppp)",
            interpretation=(
                "Cada panel compara el valor elegido del hiperparámetro entre modelos. Se aprecia "
                "que el learning rate se concentra en el rango medio-alto y el batch size alterna "
                "entre 8, 16 y 32."
            ),
            explainability=(
                "Un panel por hiperparámetro con barras por modelo (valor real anotado). "
                "Elaborado con matplotlib a 600 ppp."
            ),
        )
    with col_b:
        L.figure_card(
            "hyperparameter_heatmap.png", "Mapa de calor normalizado (600 ppp)",
            interpretation=(
                "Cada columna se normaliza a [0, 1] por separado; el color indica si un modelo usa "
                "un valor bajo o alto **relativo a los demás**. Las celdas muestran el valor real."
            ),
            explainability=(
                "Normalización min-max por columna (los hiperparámetros tienen escalas muy "
                "distintas). Un valor 0.5 indica que la columna es constante (sin rango que "
                "normalizar)."
            ),
        )


def render() -> None:
    st.subheader("Hiperparámetros · búsqueda Optuna (precargada)")
    st.caption("Espacio de búsqueda, valores ganadores y variabilidad entre folds. Solo lectura.")

    metrics = L.load_metrics()
    cv = L.load_cv() or {}
    if not metrics or not (metrics.get("models")):
        st.warning(L.NO_DATA_MSG)
        return

    st.caption(f"actualizado_at: {metrics.get('updated_at', '—')}")
    _render_espacio()
    st.divider()
    _render_best(metrics)
    st.divider()
    _render_fold_hp(cv)
    st.divider()
    _render_figures()
