"""Pestaña **Validación cruzada** · resultados reales de la CV anidada.

Fuente de datos (precargada)
----------------------------
``results/cv_results.json`` (lo escribe ``train_all_models.py`` **fold a fold**). Figuras a
600 DPI: ``cv_folds_bar.png``, ``cv_boxplot.png`` y ``cv_metric_grouped.png``.

Estrategia: folds externos (evaluación) × folds internos (selección de hiperparámetros con
Optuna). Se reporta la **media ± desviación e IC95** entre folds; la dispersión nunca se oculta.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from tabs import _loaders as L


def _folds_frame(block: dict) -> pd.DataFrame:
    rows = []
    for fold in block.get("folds") or []:
        rows.append({
            "fold": fold.get("fold"),
            "n_train": fold.get("n_train"),
            "n_val": fold.get("n_val"),
            "trials": fold.get("n_trials"),
            "F1-macro interno": fold.get("inner_f1_macro_mean"),
            "F1-macro": fold.get("f1_macro"),
            "F1-micro": fold.get("f1_micro"),
            "precisión (micro)": fold.get("precision_micro"),
            "recall (micro)": fold.get("recall_micro"),
            "F1 crítico": fold.get("critical_f1"),
            "seg": fold.get("seconds"),
        })
    return pd.DataFrame(rows).sort_values("fold")


def _per_type_frame(block: dict) -> pd.DataFrame:
    """F1 medio por tipo normalizado, agregado entre los folds externos."""
    acc: dict[str, list[float]] = {}
    for fold in block.get("folds") or []:
        for pii_type, metrics in (fold.get("per_type") or {}).items():
            acc.setdefault(pii_type, []).append(float((metrics or {}).get("f1") or 0.0))
    if not acc:
        return pd.DataFrame()
    rows = [
        {"tipo de entidad": pii_type, "F1 medio (folds)": float(np.mean(values)),
         "F1 máx": float(np.max(values)), "folds": len(values)}
        for pii_type, values in acc.items()
    ]
    return pd.DataFrame(rows).sort_values("F1 medio (folds)", ascending=False)


def _render_schema(cv: dict) -> None:
    n_outer = cv.get("n_outer_folds", 5)
    n_inner = cv.get("n_inner_folds", 3)
    c1, c2, c3 = st.columns(3)
    c1.metric("Folds externos", n_outer)
    c2.metric("Folds internos", n_inner)
    c3.metric("Semilla", cv.get("seed", 42))
    with st.expander("Esquema de partición (evita data leakage)", expanded=False):
        st.markdown(
            "- **Externo:** el pool (train + validation de ai4privacy) se divide en "
            f"**{n_outer}** particiones; cada una actúa una vez como test.\n"
            f"- **Interno:** dentro de cada train externo, **{n_inner}** particiones para "
            "seleccionar hiperparámetros con Optuna. El test reservado **nunca** participa.\n"
            "- **Métrica primaria:** F1-macro por tipo normalizado; desempate por F1 en entidades "
            "críticas."
        )
    L.explain_box(
        "La separación externo/interno es lo que define una CV **anidada**: evita el sesgo "
        "optimista de elegir hiperparámetros y evaluar sobre el mismo conjunto."
    )


def _render_aggregates(block: dict) -> None:
    summary = block.get("summary") or {}
    f1 = L.cv_summary_block(summary.get("f1_macro"))
    crit = L.cv_summary_block(summary.get("critical_f1"))
    if f1["mean"] is None:
        st.caption("Agregados pendientes (CV no finalizada).")
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("F1-macro media", L.fmt(f1["mean"]))
    c2.metric("Desviación", L.fmt(f1["std"]))
    c3.metric("IC95 (F1-macro)", f"[{L.fmt(f1['ci_lower'])}, {L.fmt(f1['ci_upper'])}]")
    c4.metric("F1 crítico medio", L.fmt(crit["mean"]))
    L.interp_box(
        f"Media **{L.fmt(f1['mean'])}** con desviación **{L.fmt(f1['std'])}** entre "
        f"**{f1['n']}** folds. Un IC95 que cruza 0 (como aquí) indica que el F1-macro absoluto es "
        "bajo y muy variable: los modelos apenas aprenden las clases raras con este presupuesto."
    )
    L.explain_box(
        "El IC95 se calcula con la t de Student sobre los folds disponibles (n pequeño → intervalo "
        "ancho). El F1-macro es intrínsecamente bajo porque se promedia con clases que casi nunca "
        "se aciertan (person_name, address) en un corpus sintético de 600 documentos de entrenamiento."
    )


def render() -> None:
    st.subheader("Validación cruzada · anidada (datos reales)")

    cv = L.load_cv()
    models = (cv or {}).get("models") or {}
    if not models or not any((blk or {}).get("folds") for blk in models.values()):
        st.warning(L.NO_DATA_MSG)
        st.info("Ejecuta `python train_all_models.py --model <A-E>` para generar los folds reales.")
        return

    st.caption(f"actualizado_at: {(cv or {}).get('updated_at', '—')}")
    _render_schema(cv)
    st.divider()

    available = [name for name in L.MODEL_ORDER if (models.get(name) or {}).get("folds")]
    selected = st.selectbox("Modelo", available)
    block = models.get(selected) or {}

    st.markdown(f"#### Resultados por fold · {selected}")
    frame = _folds_frame(block)
    L.table_card(
        frame, f"cv_folds_{selected}.xlsx", title=None,
        column_config={
            "F1-macro interno": st.column_config.NumberColumn("F1-macro interno", format="%.6f"),
            "F1-macro": st.column_config.NumberColumn("F1-macro", format="%.6f"),
            "F1-micro": st.column_config.NumberColumn("F1-micro", format="%.6f"),
            "precisión (micro)": st.column_config.NumberColumn("precisión (micro)", format="%.6f"),
            "recall (micro)": st.column_config.NumberColumn("recall (micro)", format="%.6f"),
            "F1 crítico": st.column_config.NumberColumn("F1 crítico", format="%.6f"),
        },
        interpretation=(
            "Cada fila es un fold externo. **F1-macro interno** es lo que Optuna optimizó (media de "
            "los folds internos) y **F1-macro** es el resultado en el fold externo ciego: la brecha "
            "entre ambos mide el *optimism gap*."
        ),
        explainability=(
            "``n_train``/``n_val`` documentan el tamaño de cada partición; ``trials`` es cuántas "
            "configuraciones evaluó Optuna y ``seg`` los segundos reales del fold."
        ),
    )

    st.markdown("#### Resultados agregados")
    _render_aggregates(block)

    per_type = _per_type_frame(block)
    if not per_type.empty:
        st.markdown(f"#### F1 medio por tipo de entidad · {selected}")
        L.table_card(
            per_type, f"cv_tipos_{selected}.xlsx", title=None,
            column_config={
                "F1 medio (folds)": st.column_config.NumberColumn("F1 medio (folds)", format="%.6f"),
                "F1 máx": st.column_config.NumberColumn("F1 máx", format="%.6f"),
            },
            interpretation=(
                "Ordenado de mayor a menor, revela qué tipos se detectan mejor. Los tipos "
                "estructurados y frecuentes dominan; los nombres y direcciones quedan en la cola."
            ),
            explainability=(
                "F1 por tipo **normalizado** (emparejamiento por span de caracteres), promediado "
                "entre los folds externos. Es la métrica comparable entre todas las familias."
            ),
        )

    st.divider()
    st.markdown("#### Visualizaciones entre modelos (600 ppp)")
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card(
            "cv_boxplot.png", "Dispersión del F1-macro entre folds (600 ppp)",
            interpretation=(
                "Las cajas muestran la variabilidad real por modelo. Cajas altas y estrechas "
                "indican aprendizaje estable; cajas con bigotes largos, folds muy dispares."
            ),
            explainability=(
                "Diagrama de caja (mediana, cuartiles y atípicos) del F1-macro de cada fold externo "
                "por modelo. Con solo 2 folds, la caja es una guía orientativa."
            ),
        )
    with col_b:
        L.figure_card(
            "cv_metric_grouped.png", "Métrica primaria vs desempate (600 ppp)",
            interpretation=(
                "Compara el F1-macro (métrica primaria) con el F1 en entidades críticas "
                "(desempate). Los híbridos destacan en ambos."
            ),
            explainability=(
                "Barras agrupadas de las medias de CV. Un F1 crítico mayor que el F1-macro global "
                "sugiere que el modelo concentra su acierto en tipos de alto riesgo."
            ),
        )
    L.figure_card(
        "cv_folds_bar.png", "F1-macro por modelo · media ± desviación (600 ppp)",
        interpretation=(
            "Resumen comparativo: la altura es la media y las barras de error, la desviación entre "
            "folds. Hibrido-2 encabeza; los neuronales puros quedan casi en cero."
        ),
        explainability=(
            "Barras con barras de error a partir de los folds externos de los 5 modelos. El eje Y "
            "se fija en [0, 1] para no exagerar diferencias relativas."
        ),
    )
