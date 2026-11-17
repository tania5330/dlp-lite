"""Análisis exploratorio REAL del subconjunto español de ai4privacy (+ contexto externo).

Produce ``results/eda_summary.json`` y 4 figuras a 600 DPI. Todas las cifras provienen de
la ejecución real sobre el dataset descargado; no hay valores simulados.

Se documenta explícitamente, dentro del propio JSON, que ai4privacy es **sintético** y
que mapa-eur-lex-pii solo cubre un subconjunto de tipos de entidad.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from pipeline import data as data_mod
from pipeline import paths, plotting, results_io
from pipeline.labels import (
    MAPA_NON_EVALUABLE_TYPES,
    NOT_IN_MAPA_TYPES,
    normalize_ai4,
    normalize_mapa,
)

AI4_NOTE = (
    "ai4privacy/pii-masking-400k es dato SINTÉTICO (\"This is synthetic data! Generated using "
    "proprietary algorithms\"). Es el único corpus con cobertura amplia de tipos PII en español "
    "(DNI/NIE, IBAN, credenciales, tarjetas...), por lo que se acepta como base de entrenamiento "
    "documentando esta limitación."
)
MAPA_NOTE = (
    "piimb/mapa-eur-lex-pii es texto legal REAL (EUR-LEX); la versión inglesa fue anotada a mano y "
    "las demás (incluido español) por proyección con LLM. Solo 42 documentos en total (2 por idioma). "
    "Solo se usa como conjunto de test externo."
)


def _stats(values: list[int]) -> dict:
    if not values:
        return {"count": 0}
    arr = np.asarray(values, dtype=float)
    return {
        "count": int(arr.size),
        "min": float(arr.min()),
        "max": float(arr.max()),
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "p95": float(np.percentile(arr, 95)),
        "std": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
    }


def build_eda_summary(write: bool = True) -> dict:
    """Calcula el resumen EDA a partir de los splits reales y lo persiste."""
    paths.ensure_dirs()
    results_io.initialize_results(list())

    splits = data_mod.load_ai4_splits()
    series = {name: list(splits[name]) for name in splits}

    sizes = {name: len(rows) for name, rows in series.items()}
    all_rows = [row for rows in series.values() for row in rows]

    label_counts: Counter = Counter()
    label_counts_by_split: dict[str, dict[str, int]] = {}
    normal_type_counts: Counter = Counter()
    text_lengths: list[int] = []
    entities_per_doc: list[int] = []
    span_char_total = 0
    text_char_total = 0
    text_hashes: Counter = Counter()

    for name, rows in series.items():
        per_split: Counter = Counter()
        for row in rows:
            text = row["source_text"]
            text_lengths.append(len(text))
            text_char_total += len(text)
            text_hashes[hash(text)] += 1
            labels = row["span_labels"]
            entities_per_doc.append(len(labels))
            for label in labels:
                per_split[label] += 1
                label_counts[label] += 1
                normal_type_counts[normalize_ai4(label).pii_type] += 1
            for start, end in zip(row["span_starts"], row["span_ends"]):
                span_char_total += max(0, int(end) - int(start))
        label_counts_by_split[name] = dict(per_split.most_common())

    duplicates = sum(count - 1 for count in text_hashes.values() if count > 1)

    # histogramas explícitos (para poder redibujarse sin recalcular el dataset)
    hist_counts, hist_edges = np.histogram(np.asarray(text_lengths, dtype=float), bins=50)
    epd_max = int(max(entities_per_doc)) if entities_per_doc else 0
    epd_counts, epd_edges = np.histogram(
        np.asarray(entities_per_doc, dtype=int), bins=range(0, epd_max + 2)
    )

    mapa_docs = data_mod.load_mapa_spanish()
    mapa_label_counts: Counter = Counter()
    for doc in mapa_docs:
        for label in doc["span_labels"]:
            mapa_label_counts[label] += 1
    mapa_types = sorted({normalize_mapa(lbl).pii_type for lbl in mapa_label_counts})
    mapa_evaluable = [t for t in mapa_types if t not in MAPA_NON_EVALUABLE_TYPES]

    summary = {
        "generated_at": results_io.now_iso(),
        "seed": data_mod.SPLIT_SEED,
        "language": data_mod.ES_LANGUAGE,
        "dataset": {
            "name": data_mod.AI4_DATASET,
            "synthetic": True,
            "note": AI4_NOTE,
            "split_ratios": {"train": data_mod.TRAIN_RATIO, "validation": data_mod.VAL_RATIO,
                             "test": round(1 - data_mod.TRAIN_RATIO - data_mod.VAL_RATIO, 4)},
            "stratified_by": "etiqueta de entidad más frecuente por documento",
            "sizes": sizes,
            "total_documents": len(all_rows),
        },
        "text_length": {
            **_stats(text_lengths),
            "histogram": {"counts": hist_counts.tolist(), "edges": hist_edges.tolist()},
        },
        "entities": {
            "label_counts": dict(label_counts.most_common()),
            "label_counts_by_split": label_counts_by_split,
            "normalized_type_counts": dict(normal_type_counts.most_common()),
            "unique_labels": len(label_counts),
            "entities_per_doc": _stats(entities_per_doc),
            "entities_per_doc_histogram": {
                "counts": epd_counts.tolist(), "edges": epd_edges.tolist(),
            },
        },
        "class_balance": {
            "total_entity_occurrences": int(sum(label_counts.values())),
            "total_characters": int(text_char_total),
            "pii_characters": int(span_char_total),
            "pii_char_ratio": round(span_char_total / text_char_total, 6) if text_char_total else 0.0,
            "documents_without_pii": int(sum(1 for n in entities_per_doc if n == 0)),
            "imbalance_note": (
                "Desbalance típico de NER: la clase O domina el token-level. Por eso la métrica "
                "primaria es F1-macro por tipo de entidad (no accuracy)."
            ),
        },
        "duplicates": {
            "exact_duplicate_texts": int(duplicates),
            "unique_texts": int(len(text_hashes)),
        },
        "external_dataset": {
            "name": data_mod.MAPA_DATASET,
            "language": data_mod.ES_LANGUAGE,
            "nature": "texto legal real (proyección LLM para la versión es)",
            "documents": len(mapa_docs),
            "label_counts": dict(mapa_label_counts.most_common()),
            "normalized_types": mapa_types,
            "evaluable_normalized_types": mapa_evaluable,
            "non_evaluable_normalized_types": sorted(MAPA_NON_EVALUABLE_TYPES),
            "absent_types_not_in_dataset": list(NOT_IN_MAPA_TYPES),
            "note": MAPA_NOTE,
            "usage_restriction": (
                "NUNCA se usa para entrenamiento ni búsqueda de hiperparámetros. Su único uso es "
                "evaluación final externa. El F1 en mapa NO es directamente comparable con el F1 en "
                "ai4privacy porque las distribuciones y definiciones de tipos son distintas."
            ),
        },
    }

    if write:
        results_io.write_json(paths.result_path(results_io.EDA_SUMMARY), summary)
        plotting.eda_entity_distribution(dict(label_counts.most_common()))
        plotting.eda_text_lengths(text_lengths)
        plotting.eda_entities_per_doc(entities_per_doc)
        plotting.eda_split_balance(sizes)
    return summary
