"""Carga, partición estratificada y tokenización de los datasets de PII.

Estrategia de datos (obligatoria)
---------------------------------
- Entrenamiento/validación: ``ai4privacy/pii-masking-400k`` subconjunto español
  (combinación de los splits oficiales ``train`` 33 196 + ``validation`` 8 327 = 41 523).
  NATURALEZA SINTÉTICA (documentada en los reportes).
- Split propio 70 / 15 / 15 estratificado por tipo de entidad, semilla fija (42).
  El 15 % de test de ai4privacy queda RESERVADO y no se toca hasta la evaluación final.
- La validación cruzada anidada se ejecuta sobre train + val (85 %).
- Test externo: ``piimb/mapa-eur-lex-pii`` versión es. SOLO evaluación final.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pipeline import paths
from pipeline.labels import (
    ai4_label_list,
    bio_labels,
    spans_from_privacy_mask,
    spans_from_entities,
)

AI4_DATASET = "ai4privacy/pii-masking-400k"
MAPA_DATASET = "piimb/mapa-eur-lex-pii"
ES_LANGUAGE = "es"

SPLIT_SEED = 42
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15  # test = 1 - train - val
MAX_LENGTH_DEFAULT = 256

_SPLIT_DIR = paths.DATASETS_DIR / "ai4_es_split"
_MAPA_FILE = paths.DATASETS_DIR / "mapa_es.json"


# ---------------------------------------------------------------------------
# ai4privacy
# ---------------------------------------------------------------------------
def _strat_key(mask: list[dict]) -> str:
    """Clave de estratificación: etiqueta de entidad más frecuente del documento.

    Los textos sin PII se agrupan en ``__none__``. Las etiquetas muy raras se agrupan
    en ``__rare__`` para evitar que ``train_test_split`` falle por estratos diminutos.
    """
    if not mask:
        return "__none__"
    counts: dict[str, int] = {}
    for entity in mask:
        label = str(entity["label"])
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return "__none__"
    return max(counts.items(), key=lambda kv: kv[1])[0]


def _to_records(dataset) -> list[dict[str, Any]]:
    """Normaliza un Dataset de ai4privacy a una lista de registros planos."""
    records: list[dict[str, Any]] = []
    for row in dataset:
        spans = spans_from_privacy_mask(row.get("privacy_mask") or [])
        records.append(
            {
                "uid": str(row.get("uid")),
                "source_text": row["source_text"],
                "span_starts": [s[0] for s in spans],
                "span_ends": [s[1] for s in spans],
                "span_labels": [s[2] for s in spans],
                "strat_key": _strat_key(row.get("privacy_mask") or []),
            }
        )
    return records


def _rare_filter(records: list[dict], min_count: int = 3) -> None:
    """Reasigna a ``__rare__`` las claves de estratificación con muy pocos ejemplos."""
    counts: dict[str, int] = {}
    for rec in records:
        counts[rec["strat_key"]] = counts.get(rec["strat_key"], 0) + 1
    for rec in records:
        if counts[rec["strat_key"]] < min_count:
            rec["strat_key"] = "__rare__"


def build_ai4_splits(force: bool = False) -> "DatasetDict":  # noqa: F821
    """Construye (o carga de disco) los splits 70/15/15 del subconjunto español."""
    from datasets import Dataset, DatasetDict

    if not force and (_SPLIT_DIR / "dataset_dict.json").exists():
        return DatasetDict.load_from_disk(str(_SPLIT_DIR))

    from datasets import load_dataset
    import numpy as np
    from sklearn.model_selection import StratifiedShuffleSplit

    frames = []
    for official_split in ("train", "validation"):
        ds = load_dataset(AI4_DATASET, split=official_split)
        frames.append(ds.filter(lambda x: x.get("language") == ES_LANGUAGE))

    combined = _concat(frames)
    records = _to_records(combined)
    _rare_filter(records)

    full = Dataset.from_list(records)
    keys = [rec["strat_key"] for rec in records]

    # Split estratificado determinista (la estratificación nativa del Dataset exige una
    # columna ClassLabel; usamos StratifiedShuffleSplit sobre los índices).
    splitter1 = StratifiedShuffleSplit(n_splits=1, test_size=1.0 - TRAIN_RATIO, random_state=SPLIT_SEED)
    train_idx, rest_idx = next(splitter1.split(np.zeros(len(keys)), keys))
    rest_keys = [keys[int(i)] for i in rest_idx]

    splitter2 = StratifiedShuffleSplit(n_splits=1, test_size=0.5, random_state=SPLIT_SEED)
    val_sub, test_sub = next(splitter2.split(np.zeros(len(rest_keys)), rest_keys))
    val_idx = [int(rest_idx[i]) for i in val_sub]
    test_idx = [int(rest_idx[i]) for i in test_sub]

    split = DatasetDict({
        "train": full.select([int(i) for i in train_idx]),
        "validation": full.select(val_idx),
        "test": full.select(test_idx),
    })
    paths.DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    split.save_to_disk(str(_SPLIT_DIR))
    return split


def _concat(datasets_list: list):
    """Concatena datasets preservando el orden (evita dependencia de ``concatenate_datasets``)."""
    if len(datasets_list) == 1:
        return datasets_list[0]
    from datasets import concatenate_datasets

    return concatenate_datasets(datasets_list)


def load_ai4_splits(force: bool = False):
    """Punto de entrada: splits 70/15/15 (train/validation/test) de ai4privacy es."""
    return build_ai4_splits(force=force)


def load_cv_pool(force: bool = False):
    """Pool para la CV anidada = train + validation (85 %), con semilla fija."""
    from datasets import concatenate_datasets

    split = load_ai4_splits(force=force)
    return concatenate_datasets([split["train"], split["validation"]])


def load_reserved_test(force: bool = False):
    """15 % reservado de ai4privacy (NO tocar durante la CV)."""
    return load_ai4_splits(force=force)["test"]


# ---------------------------------------------------------------------------
# mapa-eur-lex-pii (test externo)
# ---------------------------------------------------------------------------
def load_mapa_spanish(force: bool = False) -> list[dict]:
    """Carga los documentos españoles de mapa-eur-lex-pii como lista de registros."""
    if not force and _MAPA_FILE.exists():
        return json.loads(_MAPA_FILE.read_text(encoding="utf-8"))

    from datasets import load_dataset

    ds = load_dataset(MAPA_DATASET, split="test")
    es = ds.filter(lambda x: x.get("language") == ES_LANGUAGE)
    records: list[dict] = []
    for row in es:
        spans = spans_from_entities(row.get("entities") or [])
        records.append(
            {
                "uid": str(row.get("uid")),
                "source_text": row["text"],
                "span_starts": [s[0] for s in spans],
                "span_ends": [s[1] for s in spans],
                "span_labels": [s[2] for s in spans],
            }
        )
    paths.DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    _MAPA_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


# ---------------------------------------------------------------------------
# Tokenización con alineación por offsets
# ---------------------------------------------------------------------------
def tokenize_records(records: list[dict], tokenizer, max_length: int = MAX_LENGTH_DEFAULT):
    """Tokeniza registros y calcula etiquetas BIO alineadas por offsets de carácter.

    Devuelve un ``Dataset`` con las columnas del tokenizador + ``labels`` (ids BIO,
    con ``-100`` en tokens especiales y subwords no iniciales fuera de span) y conserva
    ``uid``, ``source_text`` y los spans dorados para la evaluación a nivel de span.
    """
    from datasets import Dataset

    labels = bio_labels(ai4_label_list())
    label2id = {name: idx for idx, name in enumerate(labels)}

    def _encode(record: dict) -> dict:
        text = record["source_text"]
        enc = tokenizer(text, truncation=True, max_length=max_length, return_offsets_mapping=True)
        offsets = enc.pop("offset_mapping")
        span_starts = record.get("span_starts") or []
        span_ends = record.get("span_ends") or []
        span_labels = record.get("span_labels") or []

        token_labels = [-100] * len(offsets)
        for start, end, label in zip(span_starts, span_ends, span_labels):
            b_id = label2id.get(f"B-{label}")
            i_id = label2id.get(f"I-{label}")
            if b_id is None:
                continue
            first = True
            for idx, (o_start, o_end) in enumerate(offsets):
                if o_end <= start or o_start >= end or o_start == o_end:
                    continue
                token_labels[idx] = b_id if first else i_id
                first = False
        # los tokens especiales nunca aportan pérdida
        token_labels = [(-100 if offsets[i][0] == offsets[i][1] else token_labels[i]) for i in range(len(offsets))]
        enc["labels"] = token_labels
        enc["uid"] = record["uid"]
        enc["source_text"] = text
        enc["span_starts"] = list(span_starts)
        enc["span_ends"] = list(span_ends)
        enc["span_labels"] = list(span_labels)
        return enc

    return Dataset.from_list([_encode(rec) for rec in records])


def gold_spans(record: dict) -> list[tuple[int, int, str]]:
    """Reconstruye los spans dorados de un registro del dataset tokenizado."""
    return list(zip(record["span_starts"], record["span_ends"], record["span_labels"]))


def dataset_as_records(dataset) -> list[dict]:
    """Convierte un Dataset tokenizado en registros ligeros (uid, texto y spans)."""
    out: list[dict] = []
    for row in dataset:
        out.append(
            {
                "uid": row["uid"],
                "source_text": row["source_text"],
                "span_starts": row["span_starts"],
                "span_ends": row["span_ends"],
                "span_labels": row["span_labels"],
            }
        )
    return out


def bio_label_names() -> list[str]:
    return bio_labels(ai4_label_list())


def label_list() -> list[str]:
    return ai4_label_list()
