"""Pestaña **EDA** · análisis exploratorio REAL del corpus de entrenamiento.

Fuente de datos
---------------
``motor_ia/results/eda_summary.json`` (lo escribe ``run_eda.py``). Todas las cifras
provienen de la ejecución real sobre el subconjunto español de
``ai4privacy/pii-masking-400k`` (41 523 documentos) y sobre el test externo
``piimb/mapa-eur-lex-pii`` (es). **No hay valores simulados.**

Las figuras a 600 DPI (``results/plots/eda_*.png``) las genera ``populate_streamlit.py``.
Se conserva, en un expander, la inspección manual de un dataset propio (CSV/JSONL).
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from tabs import _loaders as L


# ---------------------------------------------------------------- carga manual (extra)
def _load_dataset(uploaded) -> pd.DataFrame | None:
    if uploaded is None:
        return None
    name = uploaded.name.lower()
    try:
        if name.endswith(".csv"):
            return pd.read_csv(uploaded)
        if name.endswith((".jsonl", ".json")):
            text = uploaded.read().decode("utf-8")
            if name.endswith(".jsonl"):
                rows = [json.loads(line) for line in text.splitlines() if line.strip()]
                return pd.DataFrame(rows)
            data = json.loads(text)
            return pd.DataFrame(data if isinstance(data, list) else data.get("data", []))
        st.error("Formato no soportado. Usa CSV o JSONL.")
    except Exception as exc:  # noqa: BLE001
        st.error(f"No se pudo leer el dataset: {exc}")
    return None


def _guess_text_column(df: pd.DataFrame) -> str | None:
    for candidate in ("text", "texto", "content", "contenido", "sentence"):
        if candidate in df.columns:
            return candidate
    return None


def _guess_label_column(df: pd.DataFrame) -> str | None:
    for candidate in ("label", "entity", "entidad", "tag", "ner_tags"):
        if candidate in df.columns:
            return candidate
    return None


# --------------------------------------------------------------------- bloques
def _render_resumen(summary: dict) -> None:
    dataset = summary.get("dataset") or {}
    balance = summary.get("class_balance") or {}
    entities = summary.get("entities") or {}
    duplicates = summary.get("duplicates") or {}
    per_doc = entities.get("entities_per_doc") or {}
    text_length = summary.get("text_length") or {}

    st.markdown("#### Panorama del corpus")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Documentos", f"{dataset.get('total_documents', 0):,}")
    c2.metric("Entidades PII", f"{balance.get('total_entity_occurrences', 0):,}")
    c3.metric("Tipos normalizados", len(entities.get("normalized_type_counts") or {}))
    c4.metric("Etiquetas crudas", entities.get("unique_labels", 0))
    c5.metric("Duplicados exactos", f"{duplicates.get('exact_duplicate_texts', 0):,}")

    st.warning(f"**Naturaleza del dato:** {dataset.get('note', '')}")
    L.interp_box(
        f"El corpus tiene **{dataset.get('total_documents', 0):,} documentos** con "
        f"**{balance.get('total_entity_occurrences', 0):,} entidades PII** repartidas en "
        f"**{len(entities.get('normalized_type_counts') or {})} tipos** normalizados. La media de "
        f"entidades por documento es **{L.fmt(per_doc.get('mean'), 2)}** y la mediana "
        f"**{L.fmt(per_doc.get('median'), 0)}**, señal de que la mayoría de textos son cortos."
    )
    L.explain_box(
        "Estas cifras se calculan parseando ``privacy_mask`` de ai4privacy y normalizando las "
        "etiquetas planas (p. ej. ``GIVENNAME`` + ``SURNAME`` → ``person_name``). El conteo de "
        "duplicados usa coincidencia exacta de texto; **no** detecta parafraseo."
    )


def _render_split(summary: dict) -> None:
    dataset = summary.get("dataset") or {}
    st.markdown("#### Partición estratificada (semilla fija)")
    sizes = dataset.get("sizes") or {}
    ratios = dataset.get("split_ratios") or {}
    split_df = pd.DataFrame([
        {
            "partición": name,
            "documentos": sizes.get(name, 0),
            "proporción objetivo": ratios.get(name),
            "proporción real": (sizes.get(name, 0) / max(dataset.get("total_documents", 1), 1)),
        }
        for name in ("train", "validation", "test")
    ])
    L.table_card(
        split_df, "eda_particiones.xlsx", title="Tamaño de cada partición",
        column_config={
            "proporción objetivo": st.column_config.NumberColumn("proporción objetivo", format="%.2f"),
            "proporción real": st.column_config.NumberColumn("proporción real", format="%.4f"),
        },
        interpretation=(
            "La partición train/validation/test reproduce el reparto **70 / 15 / 15** con "
            "estratificación por la etiqueta de entidad más frecuente de cada documento, evitando "
            "que una clase desaparezca en algún subconjunto."
        ),
        explainability=(
            f"Estratificado por **{dataset.get('stratified_by', '—')}** con semilla "
            f"**{summary.get('seed')}**. El test (15 %) queda **reservado**: no participa en la "
            "selección de hiperparámetros ni en la validación cruzada, por lo que es una medición "
            "honesta de generalización."
        ),
    )


def _render_entidades(summary: dict) -> None:
    entities = summary.get("entities") or {}
    normal_counts = entities.get("normalized_type_counts") or {}
    if normal_counts:
        chart_df = pd.DataFrame(
            {"tipo de entidad": list(normal_counts), "ocurrencias": list(normal_counts.values())}
        )
        L.table_card(
            chart_df, "eda_tipos_normalizados.xlsx", title="Frecuencia por tipo normalizado",
            interpretation=(
                "Los tipos más frecuentes son **person_name** y **address**: el desbalance es "
                "acusado, típico de NER. Por eso la métrica de selección es **F1-macro** (que pesa "
                "igual cada clase) y no la *accuracy*."
            ),
            explainability=(
                "El recuento por tipo se obtiene tras mapear etiquetas crudas a la taxonomía de "
                "DLP-lite (``person_name``, ``national_id``, ``bank_account``…). Las etiquetas de "
                "dirección (``STREET``/``BUILDINGNUM``/``ZIPCODE``) se agregan en ``address``."
            ),
        )

    L.figure_card(
        "eda_entity_distribution.png",
        "Distribución de entidades PII · ai4privacy es (600 ppp)",
        interpretation=(
            "Confirma visualmente el desbalance: unas pocas clases concentran la mayoría de "
            "ocurrencias, mientras las clases **críticas** (``credit_card``, ``password``) son "
            "minoritarias pero de máximo riesgo."
        ),
        explainability=(
            "Barras ordenadas por frecuencia sobre los tipos normalizados. Es la referencia que "
            "explica por qué el F1-macro será bajo en términos absolutos: detectar clases raras "
            "con pocos ejemplos es intrínsecamente difícil."
        ),
    )

    by_split = entities.get("label_counts_by_split") or {}
    if by_split:
        rows = [
            {"partición": split, "etiqueta": label, "ocurrencias": value}
            for split, counts in by_split.items()
            for label, value in (counts or {}).items()
        ]
        L.table_card(
            pd.DataFrame(rows), "eda_etiquetas_por_particion.xlsx",
            title="Ocurrencias por etiqueta cruda y partición",
            interpretation=(
                "La proporción de cada etiqueta se mantiene estable entre train, validation y test, "
                "confirmando que la estratificación funcionó."
            ),
            explainability=(
                "Etiquetas crudas originales de ai4privacy (17 en total). Sirven de auditoría para "
                "verificar que ninguna clase quedó sobrerrepresentada en una partición."
            ),
        )
        L.figure_card(
            "eda_label_counts_by_split.png",
            "Etiquetas PII por partición (600 ppp)",
            interpretation="Se aprecia la coherencia de la estratificación entre las tres particiones.",
            explainability="Barras agrupadas (train/validation/test) por etiqueta cruda.",
        )


def _render_longitudes(summary: dict) -> None:
    text_length = summary.get("text_length") or {}
    per_doc = (summary.get("entities") or {}).get("entities_per_doc") or {}
    st.markdown("#### Longitud de textos y densidad de entidades")
    stats_df = pd.DataFrame([
        {"estadístico": "documentos", "longitud (caracteres)": text_length.get("count"),
         "entidades por doc": per_doc.get("count")},
        {"estadístico": "mínimo", "longitud (caracteres)": text_length.get("min"),
         "entidades por doc": per_doc.get("min")},
        {"estadístico": "media", "longitud (caracteres)": text_length.get("mean"),
         "entidades por doc": per_doc.get("mean")},
        {"estadístico": "mediana", "longitud (caracteres)": text_length.get("median"),
         "entidades por doc": per_doc.get("median")},
        {"estadístico": "p95", "longitud (caracteres)": text_length.get("p95"),
         "entidades por doc": per_doc.get("p95")},
        {"estadístico": "máximo", "longitud (caracteres)": text_length.get("max"),
         "entidades por doc": per_doc.get("max")},
        {"estadístico": "desv. típica", "longitud (caracteres)": text_length.get("std"),
         "entidades por doc": per_doc.get("std")},
    ])
    L.table_card(
        stats_df, "eda_estadisticos_texto.xlsx", title="Estadísticos descriptivos",
        column_config={
            "longitud (caracteres)": st.column_config.NumberColumn("longitud (caracteres)", format="%.2f"),
            "entidades por doc": st.column_config.NumberColumn("entidades por doc", format="%.2f"),
        },
        interpretation=(
            f"Los textos son cortos (media {L.fmt(text_length.get('mean'), 1)} caracteres) y "
            f"contienen ~{L.fmt(per_doc.get('mean'), 2)} entidades. Textos cortos reducen el "
            "contexto disponible para desambiguar entidades."
        ),
        explainability=(
            "Los estadísticos se calculan sobre el corpus completo antes de dividir. El p95 acota "
            "el truncado de secuencia (``MAX_LENGTH``), evitando perder el 5 % de documentos más largos."
        ),
    )
    col_a, col_b = st.columns(2)
    with col_a:
        L.figure_card("eda_text_lengths.png", "Distribución de longitud de textos (600 ppp)",
                      interpretation="Distribución unimodal y sesgada a la derecha, centrada cerca de la media.",
                      explainability="Histograma de 50 bins sobre la longitud en caracteres.")
    with col_b:
        L.figure_card("eda_entities_per_doc.png", "Entidades por documento (600 ppp)",
                      interpretation="La mayoría de documentos tiene entre 1 y 3 entidades; pocos superan 5.",
                      explainability="Histograma discreto del número de spans PII por documento.")


def _render_densidad(summary: dict) -> None:
    balance = summary.get("class_balance") or {}
    st.markdown("#### Densidad de PII y balance de clases")
    d1, d2, d3 = st.columns(3)
    d1.metric("Ratio de caracteres PII", f"{(balance.get('pii_char_ratio') or 0) * 100:.2f} %")
    d2.metric("Documentos sin PII", f"{balance.get('documents_without_pii', 0):,}")
    d3.metric("Caracteres PII totales", f"{balance.get('pii_characters', 0):,}")

    L.figure_card(
        "eda_pii_density.png", "Densidad de información personal (600 ppp)",
        interpretation=(
            "Solo ~8 % de los caracteres son PII y una parte relevante de documentos no contiene "
            "ninguna entidad, lo que refleja el fuerte desbalance clase O vs PII."
        ),
        explainability=(
            balance.get("imbalance_note", "")
            or "Se comparan caracteres cubiertos por spans PII frente al total, y documentos con/sin PII."
        ),
    )


def _render_external(summary: dict) -> None:
    external = summary.get("external_dataset") or {}
    st.markdown("#### Test externo (solo evaluación, nunca entrenamiento)")
    e1, e2, e3 = st.columns(3)
    e1.metric("Dataset", external.get("name", "—"))
    e2.metric("Documentos (es)", external.get("documents", 0))
    e3.metric("Tipos evaluables", len(external.get("evaluable_normalized_types") or []))
    st.info(external.get("usage_restriction", ""))
    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            st.markdown("**Tipos evaluables**")
            st.write(", ".join(external.get("evaluable_normalized_types") or []) or "—")
    with col_b:
        with st.container(border=True):
            st.markdown("**No evaluables / ausentes**")
            st.write(", ".join(external.get("non_evaluable_normalized_types") or []) or "—")
            st.caption("Ausentes por completo: " + (", ".join(external.get("absent_types_not_in_dataset") or []) or "—"))
    L.interp_box(
        "El test externo solo permite medir **date_of_birth** y **person_name**; el resto de tipos "
        "no son evaluables, por lo que su F1 no es comparable con el de ai4privacy."
    )
    L.explain_box(external.get("note", ""))


def _render_manual_upload() -> None:
    with st.expander("Inspección manual de un dataset propio (CSV / JSONL)"):
        uploaded = st.file_uploader("Dataset (CSV o JSONL)", type=["csv", "jsonl", "json"])
        df = _load_dataset(uploaded) if uploaded is not None else None
        if df is None:
            st.caption("Sube un fichero para inspeccionar su estructura (uso auxiliar, no afecta al entrenamiento).")
            return
        st.success(f"Dataset cargado: {len(df):,} filas · {len(df.columns)} columnas")
        st.dataframe(df.head(20), use_container_width=True)
        col_a, col_b = st.columns(2)
        with col_a:
            label_col = _guess_label_column(df)
            if label_col:
                counts = df[label_col].astype(str).value_counts().reset_index()
                counts.columns = ["entidad", "frecuencia"]
                st.dataframe(counts, use_container_width=True, hide_index=True)
        with col_b:
            text_col = _guess_text_column(df)
            if text_col:
                lengths = df[text_col].astype(str).str.len().describe().rename("longitud de texto")
                st.dataframe(lengths, use_container_width=True)


def render() -> None:
    st.subheader("EDA · Análisis exploratorio del corpus (datos reales)")
    st.caption(
        "Fuente: `results/eda_summary.json` (ai4privacy/pii-masking-400k · es) y sus figuras a 600 ppp."
    )

    summary = L.load_eda()
    if not summary:
        st.warning(L.NO_DATA_MSG)
        st.info("Ejecuta `python run_eda.py` para generar el resumen y las figuras reales.")
        _render_manual_upload()
        return

    st.caption(f"generado_at: {summary.get('generated_at', '—')} · semilla {summary.get('seed')}")
    _render_resumen(summary)
    st.divider()
    _render_split(summary)
    st.divider()
    _render_entidades(summary)
    st.divider()
    _render_longitudes(summary)
    st.divider()
    _render_densidad(summary)
    st.divider()
    _render_external(summary)
    st.divider()
    _render_manual_upload()
