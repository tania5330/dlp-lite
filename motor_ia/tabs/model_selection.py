"""Pestaña **Selección de modelo** · ranking real, detalle por tipo y promoción.

Fuente de datos (precargada)
----------------------------
- ``results/model_comparison.json`` (lo escribe ``evaluate_and_select.py``).
- ``results/model_metrics.json`` → ``reserved_test`` (test reservado, 15 %) y ``per_type``.
- ``results/model_registry.json`` → modelo promovido a ``production_model/``.
- Figuras ``selection_ranking.png`` y ``external_vs_cv.png`` (600 DPI).

Regla de selección
------------------
1. Mayor **F1-macro** medio en la validación cruzada anidada (ai4privacy es).
2. Desempate: mayor **F1 en entidades críticas** (DNI/NIE, IBAN/cuenta, credenciales, tarjeta).
El rendimiento en ``piimb/mapa-eur-lex-pii`` se muestra como referencia, **nunca decide**.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from detector_service import get_detector
from integrations.dlp_backend_client import DLPBackendClient
from tabs import _loaders as L

# Tipos normalizados que actúan como desempate (derivados de CRITICAL_AI4_LABELS).
CRITICAL_TYPES = ("national_id", "social_security", "credit_card", "password",
                  "bank_account", "tax_id", "driver_license")


def _rows_frame(rows: list[dict]) -> pd.DataFrame:
    out = []
    for row in rows:
        ci = row.get("f1_macro_ci") or [None, None]
        out.append({
            "ranking": row.get("rank"),
            "modelo": row.get("model"),
            "sub-tarea": row.get("subtask"),
            "tipo": row.get("kind"),
            "F1-macro (CV)": row.get("f1_macro"),
            "desv": row.get("f1_macro_std"),
            "IC95 inf": ci[0],
            "IC95 sup": ci[1],
            "F1 crítico": row.get("critical_f1"),
            "F1 test reservado": row.get("test_f1_macro"),
            "F1 test externo": row.get("external_f1_macro"),
            "estado": row.get("status"),
        })
    return pd.DataFrame(out)


# --------------------------------------------------------------------- bloques
def _render_criteria() -> None:
    st.markdown("#### Criterio de selección")
    with st.container(border=True):
        st.markdown(
            "1. **Métrica primaria:** mayor *F1-macro medio* en la validación cruzada anidada "
            "sobre ai4privacy es (pesa igual cada tipo de entidad, clave en un problema "
            "desbalanceado).\n"
            "2. **Desempate:** mayor *F1 en entidades críticas* (``national_id``, "
            "``social_security``, ``credit_card``, ``password``, ``bank_account``, ``tax_id``, "
            "``driver_license``).\n"
            "3. El F1 en ``piimb/mapa-eur-lex-pii`` es **solo informativo** (texto legal real con "
            "proyección LLM; no comparable en escala)."
        )
    L.explain_box(
        "El ranking se calcula íntegramente en ``evaluate_and_select.py`` a partir de las "
        "predicciones reales por documento y por fold. Streamlit **no recalcula** nada: solo lee "
        "``model_comparison.json``."
    )


def _render_ranking(rows: list[dict]) -> None:
    comparison = L.load_comparison() or {}
    best = comparison.get("best_model")
    if best:
        st.success(f"Mejor modelo según el criterio del enunciado: **{best}**")

    frame = _rows_frame(rows)
    L.table_card(
        frame, "seleccion_ranking.xlsx", title="Ranking comparativo de los 5 modelos",
        column_config={
            "F1-macro (CV)": st.column_config.NumberColumn("F1-macro (CV)", format="%.6f"),
            "desv": st.column_config.NumberColumn("desv", format="%.6f"),
            "IC95 inf": st.column_config.NumberColumn("IC95 inf", format="%.6f"),
            "IC95 sup": st.column_config.NumberColumn("IC95 sup", format="%.6f"),
            "F1 crítico": st.column_config.NumberColumn("F1 crítico", format="%.6f"),
            "F1 test reservado": st.column_config.NumberColumn("F1 test reservado", format="%.6f"),
            "F1 test externo": st.column_config.NumberColumn("F1 test externo", format="%.6f"),
        },
        interpretation=(
            "Los **modelos híbridos** (Hibrido-1 y Hibrido-2) superan a los puros: la fusión "
            "Regex + neuronal recupera identificadores estructurados que un modelo neuronal aislado "
            "no aprende con pocos datos. Hibrido-2 lidera en F1-macro y también en el test reservado."
        ),
        explainability=(
            "**F1-macro (CV)** = media de los folds externos (métrica primaria). **desv** entrega la "
            "dispersión real entre folds. **IC95** es el intervalo de confianza del F1-macro. "
            "**F1 externo** proviene de mapa-eur-lex-pii y no es comparable directamente."
        ),
    )


def _render_reserved_detail(metrics: dict) -> None:
    st.markdown("#### Detalle en el test reservado (15 % de ai4privacy es)")
    rows = []
    for name in L.MODEL_ORDER:
        entry = (metrics.get("models") or {}).get(name) or {}
        res = entry.get("reserved_test") or {}
        if not res:
            continue
        rows.append({
            "modelo": name,
            "F1-macro": res.get("f1_macro"),
            "F1-micro": res.get("f1_micro"),
            "precisión (micro)": res.get("precision_micro"),
            "recall (micro)": res.get("recall_micro"),
            "F1 crítico": res.get("critical_f1"),
            "docs": res.get("n_documents"),
        })
    if not rows:
        st.caption("Sin resultados del test reservado.")
        return
    L.table_card(
        pd.DataFrame(rows), "seleccion_test_reservado.xlsx",
        title="Métricas sobre el conjunto reservado (nunca usado en CV ni Optuna)",
        column_config={
            "F1-macro": st.column_config.NumberColumn("F1-macro", format="%.6f"),
            "F1-micro": st.column_config.NumberColumn("F1-micro", format="%.6f"),
            "precisión (micro)": st.column_config.NumberColumn("precisión (micro)", format="%.6f"),
            "recall (micro)": st.column_config.NumberColumn("recall (micro)", format="%.6f"),
            "F1 crítico": st.column_config.NumberColumn("F1 crítico", format="%.6f"),
        },
        interpretation=(
            "El **recall-micro** de Hibrido-2 es notablemente mayor que el del resto: detecta más "
            "spans reales a costa de precisión (más falsos positivos). En un DLP esto suele ser "
            "preferible, porque **omitir** un dato sensible es más costoso que marcarlo de más."
        ),
        explainability=(
            "El test reservado es el 15 % de ai4privacy que queda **fuera** del pool de CV. Estas "
            "métricas son la medición más honesta de generalización dentro del mismo dominio."
        ),
    )


def _render_critical_types(metrics: dict) -> None:
    st.markdown("#### F1 por tipo crítico (desempate)")
    rows = []
    for name in L.MODEL_ORDER:
        entry = (metrics.get("models") or {}).get(name) or {}
        per_type = (entry.get("reserved_test") or {}).get("per_type") or {}
        row = {"modelo": name}
        for pii_type in CRITICAL_TYPES:
            row[pii_type] = (per_type.get(pii_type) or {}).get("f1")
        rows.append(row)
    if not rows:
        st.caption("Sin desglose por tipo.")
        return
    frame = pd.DataFrame(rows)
    L.table_card(
        frame, "seleccion_tipos_criticos.xlsx",
        title="F1 del test reservado en las entidades de máximo riesgo",
        column_config={t: st.column_config.NumberColumn(t, format="%.4f") for t in CRITICAL_TYPES},
        interpretation=(
            "Solo los modelos híbridos logran F1 > 0 en tipos críticos: Hibrido-2 rescata "
            "``credit_card`` y ``national_id`` con F1 apreciables, mientras los neuronales puros "
            "rinden ~0. Esto justifica el desempate por entidades críticas."
        ),
        explainability=(
            "Un valor ``—``/``0`` significa que ningún span de ese tipo se emparejó correctamente. "
            "En un corpus con muchísimos falsos positivos la precisión por tipo es muy baja, por "
            "lo que el F1 absoluto se mantiene pequeño aunque el recall sea alto."
        ),
    )


def _render_figures() -> None:
    st.markdown("#### Visualizaciones (600 ppp)")
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card(
            "selection_ranking.png", "Comparativa de métricas por modelo (600 ppp)",
            interpretation=(
                "Agrupa las cuatro métricas clave (F1 CV, F1 crítico, test reservado y test "
                "externo). Hibrido-2 domina en todas salvo el externo, donde los valores son "
                "residuales por la naturaleza de mapa-eur-lex-pii."
            ),
            explainability=(
                "Barras agrupadas por modelo a partir de ``model_comparison.json``. "
                "El F1 externo se incluye solo como referencia."
            ),
        )
    with col_b:
        L.figure_card(
            "external_vs_cv.png", "Generalización: CV vs test externo (600 ppp)",
            interpretation=(
                "Cada punto es un modelo. La nube se concentra en la esquina inferior izquierda: "
                "el F1 en el test externo cae respecto al de CV, evidenciando el **cambio de "
                "dominio** (datos sintéticos → texto legal real)."
            ),
            explainability=(
                "Dispersión F1-macro CV (eje X) frente a F1-macro mapa (eje Y). Las escalas son "
                "distintas y el conjunto externo tiene solo 2 documentos, por lo que un punto alto "
                "no implica superioridad."
            ),
        )


def _render_registry() -> None:
    registry = L.load_registry()
    models = (registry or {}).get("models") or {}
    best = (registry or {}).get("best_model")
    with st.expander("Registro del modelo promovido (model_registry.json)", expanded=bool(best)):
        if not models:
            st.caption("Aún no se ha promovido ningún modelo. Ejecuta `python evaluate_and_select.py`.")
            return
        for name, entry in models.items():
            marker = " (ganador)" if name == best else ""
            st.markdown(f"**{name}**{marker}")
            st.json({
                "source_dir": entry.get("source_dir"),
                "production_model_dir": entry.get("production_model_dir"),
                "langflow_export": entry.get("langflow_export"),
                "promoted_at": entry.get("promoted_at"),
                "metrics": entry.get("metrics"),
            })


def _render_promotion(rows: list[dict]) -> None:
    st.markdown("#### Promoción en caliente")
    detector = get_detector()
    st.info(f"Modelo activo actual: **{detector.active_model}** · cargado: {detector.loaded_model or '—'}")

    col_sel, col_btn = st.columns([2, 1])
    with col_sel:
        options = [str(r.get("model")) for r in rows]
        selected = st.selectbox("Modelo a activar", options)
    with col_btn:
        st.write("")
        promote = st.button("Activar en producción", type="primary", use_container_width=True)

    if promote and selected:
        result = detector.promote(selected)
        event = {
            "type": "model_promotion",
            "category": "system",
            "severity": "info",
            "snippet": f"Modelo activo: {selected}",
            "confidence": 1.0,
        }
        notification = DLPBackendClient().notify_dlp_backend_sync(event, origin="motor_ia.model_promotion")
        st.success(f"Modelo activo: {result['active_model']} (se cargará en la próxima inferencia).")
        if notification.get("ok"):
            st.caption("Backend DLP-lite notificado correctamente.")
        else:
            st.caption(f"Backend DLP-lite no notificado ({notification.get('error')}).")

    st.caption(
        "La promoción definitiva (pesos **movidos** a `production_model/`, única copia; "
        "`best_model/` como enlace) la realiza `python evaluate_and_select.py`. Este botón sólo "
        "activa el modelo en inferencia."
    )


def render() -> None:
    st.subheader("Selección de modelo · comparativa, desglose y promoción")
    st.caption("Ranking por F1-macro en CV anidada (desempate por F1 en entidades críticas).")

    comparison = L.load_comparison()
    metrics = L.load_metrics() or {}
    rows = (comparison or {}).get("rows") or []
    if not rows:
        st.warning(L.NO_DATA_MSG)
        return

    st.caption(f"actualizado_at: {(comparison or {}).get('updated_at', '—')}")
    _render_criteria()
    st.divider()
    _render_ranking(rows)
    st.divider()
    _render_reserved_detail(metrics)
    st.divider()
    _render_critical_types(metrics)
    st.divider()
    _render_figures()
    st.divider()
    _render_registry()
    st.divider()
    _render_promotion(rows)
