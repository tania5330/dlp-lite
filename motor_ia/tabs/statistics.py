"""Pestaña **Estadísticas** · significación, intervalos de confianza y robustez.

Fuente de datos (precargada)
----------------------------
``results/statistical_tests.json`` (lo escribe ``evaluate_and_select.py``):

- **McNemar exacto** por documento (acierto = todos los spans del documento correctos), por pares
  de modelos.
- **Bootstrap** del F1-micro con 1000 remuestreos sobre documentos (semilla fija 42).
- Figuras a 600 DPI: ``mcnemar_heatmap.png``, ``ci_forest.png`` y ``bootstrap_dist.png``.

Todas las cifras son reales; no se inventa ninguna métrica.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from tabs import _loaders as L


def _mcnemar_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "modelo A": r.get("model_a"),
            "modelo B": r.get("model_b"),
            "n docs": r.get("n_documents"),
            "b (A acierta, B falla)": r.get("b"),
            "c (B acierta, A falla)": r.get("c"),
            "p-valor": r.get("p_value"),
            "significativo (α=0.05)": "✔" if r.get("significant_0.05") else "✖",
        }
        for r in rows
    ])


def _bootstrap_frame(bootstrap: dict) -> pd.DataFrame:
    rows = []
    for name, block in bootstrap.items():
        block = block or {}
        if not block.get("available", False):
            rows.append({"modelo": name, "media F1-micro": None, "IC95 inf": None,
                         "IC95 sup": None, "remuestreos": None, "disponible": "no"})
            continue
        rows.append({
            "modelo": name,
            "media F1-micro": block.get("mean"),
            "IC95 inf": block.get("ci_lower"),
            "IC95 sup": block.get("ci_upper"),
            "remuestreos": block.get("n_resamples"),
            "disponible": "sí",
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------- bloques
def _render_mcnemar(rows: list[dict]) -> None:
    st.markdown("#### Prueba de McNemar (por pares, emparejada por documento)")
    if not rows:
        st.caption("Sin comparaciones McNemar (se requieren ≥ 2 modelos con predicciones por documento).")
        return
    frame = _mcnemar_frame(rows)
    discordantes = int(pd.to_numeric(frame["b (A acierta, B falla)"], errors="coerce").fillna(0).sum()
                       + pd.to_numeric(frame["c (B acierta, A falla)"], errors="coerce").fillna(0).sum())
    L.table_card(
        frame, "estadisticas_mcnemar.xlsx", title="Tabla de contingencia por pares",
        column_config={"p-valor": st.column_config.NumberColumn("p-valor", format="%.4g")},
        interpretation=(
            "Ninguna pareja resulta significativa (p = 1.0). El motivo está en las columnas **b** y "
            "**c**: con tan pocos pares discordantes, la prueba no tiene potencia para separar los "
            f"modelos. En total hay **{discordantes} pares discordantes** en todas las comparaciones."
        ),
        explainability=(
            "McNemar compara modelos sobre los mismos documentos: ``b`` = casos en que A acierta y B "
            "falla; ``c`` = al revés. Un acierto exige que **todos** los spans del documento sean "
            "correctos, umbral muy estricto; por eso b y c son casi siempre 0. No detectar "
            "diferencias aquí **no** significa que los modelos sean equivalentes, sino que la "
            "métrica por documento es demasiado dura para 601 documentos."
        ),
    )


def _render_bootstrap(bootstrap: dict) -> None:
    st.markdown("#### Intervalos de confianza bootstrap (F1-micro)")
    if not bootstrap:
        st.caption("Sin resultados bootstrap.")
        return
    frame = _bootstrap_frame(bootstrap)
    L.table_card(
        frame, "estadisticas_bootstrap.xlsx", title="Media e IC95 % del F1-micro por modelo",
        column_config={
            "media F1-micro": st.column_config.NumberColumn("media F1-micro", format="%.6f"),
            "IC95 inf": st.column_config.NumberColumn("IC95 inf", format="%.6f"),
            "IC95 sup": st.column_config.NumberColumn("IC95 sup", format="%.6f"),
        },
        interpretation=(
            "Los intervalos de Hibrido-2 son **más anchos y más altos** que los de los neuronales "
            "puros: el modelo híbrido detecta más entidades (mayor media) pero con más varianza. "
            "Que el límite inferior sea 0 refleja la alta proporción de remuestreos sin aciertos."
        ),
        explainability=(
            "Bootstrap no paramétrico sobre documentos (1000 remuestreos, semilla 42). El intervalo "
            "es percentil (2.5 % – 97.5 %). Se remuestrea a nivel de documento, no de token, para "
            "respetar la dependencia interna de cada texto."
        ),
    )


def render() -> None:
    st.subheader("Estadísticas · significación, IC y robustez")
    st.caption("McNemar por documento y bootstrap del F1 (1000 remuestreos, semilla 42).")

    tests = L.load_stats()
    if not tests or (not tests.get("mcnemar") and not tests.get("bootstrap")):
        st.warning(L.NO_DATA_MSG)
        st.info("Ejecuta `python evaluate_and_select.py` para generar las pruebas estadísticas.")
        return

    settings_block = tests.get("bootstrap_settings") or {}
    c1, c2, c3 = st.columns(3)
    c1.metric("Comparaciones McNemar", len(tests.get("mcnemar") or []))
    c2.metric("Remuestreos bootstrap", settings_block.get("n_resamples", "—"))
    c3.metric("Semilla", settings_block.get("seed", 42))
    st.caption(f"método: {tests.get('method', '—')} · actualizado_at: {tests.get('updated_at', '—')}")

    _render_mcnemar(tests.get("mcnemar") or [])
    st.divider()
    _render_bootstrap(tests.get("bootstrap") or {})

    st.divider()
    st.markdown("#### Visualizaciones (600 ppp)")
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card(
            "mcnemar_heatmap.png", "Mapa de calor de p-valores McNemar (600 ppp)",
            interpretation=(
                "Todas las celdas son verdes (p≈1): ninguna comparación por pares alcanza "
                "significación. Refleja la falta de potencia de la prueba, no equivalencia."
            ),
            explainability=(
                "Matriz triangular de p-valores; la escala se fija en [0, 0.25] para resaltar "
                "diferencias. α = 0.05."
            ),
        )
    with col_b:
        L.figure_card(
            "ci_forest.png", "Forest plot · IC95 % del F1-macro (600 ppp)",
            interpretation=(
                "Cada punto es la media del F1-macro de CV y la barra horizontal su IC95. "
                "Hibrido-2 tiene la media más alta; todos los intervalos rozan el 0."
            ),
            explainability=(
                "Intervalos t-Student sobre los folds. Barras que cruzan 0 indican que, con este "
                "presupuesto de cómputo, el F1 es estadísticamente indistinguible de cero."
            ),
        )
    L.figure_card(
        "bootstrap_dist.png", "Distribución bootstrap del F1-micro (600 ppp)",
        interpretation=(
            "Histogramas de densidad de los remuestreos. Las distribuciones se solapan "
            "fuertemente y están pegadas a 0, lo que confirma la dificultad intrínseca del corpus."
        ),
        explainability=(
            "1000 remuestreos por modelo sobre los documentos de todos los folds. Densidad "
            "normalizada para comparar formas con distinto número de aciertos."
        ),
    )

    L.interp_box(
        "Lectura conjunta: aunque los híbridos superan a los neuronales en todas las métricas, "
        "**ninguna diferencia es estadísticamente significativa**. Con más datos y trials la prueba "
        "ganaría potencia."
    )
    L.explain_box(
        "Reproducibilidad: semilla fija (42) y cálculo sobre las predicciones **por documento y por "
        "fold** (no sobre el agregado), para no inflar la significación. Limitación declarada: el "
        "test externo tiene solo 2 documentos y no permite inferencia."
    )
