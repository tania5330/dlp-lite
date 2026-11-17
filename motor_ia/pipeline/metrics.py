"""Métricas, pruebas estadísticas e intervalos de confianza.

Métrica PRIMARIA (comparable entre todas las familias)
-----------------------------------------------------
``span_f1_macro`` / ``span_f1_micro`` sobre **tipos normalizados** con emparejamiento
exacto de límites ``(start, end, tipo)``. Se calcula igual para modelos neuronales e
híbridos, por lo que es la única base válida para seleccionar el mejor modelo.

Métrica SECUNDARIA (token-level, familia neuronal/híbrida)
----------------------------------------------------------
``token_f1_*`` calculada sobre las etiquetas BIO de ai4privacy (seqeval si está
disponible; si no, una implementación interna equivalente micro/macro).

Pruebas estadísticas
--------------------
- **McNemar**: sobre resultados emparejados por documento (acierto = conjunto de
  entidades exactamente correcto para ese documento).
- **Bootstrap**: 1000 remuestreos con reemplazo sobre documentos (semilla fija 42) para
  estimar el IC 95 % del F1-macro. No se inventan cifras: si faltan predicciones, se
  devuelve ``available=False``.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from pipeline.labels import normalize_ai4, normalize_mapa


# ---------------------------------------------------------------------------
# Métrica por span (primaria)
# ---------------------------------------------------------------------------
def _normalized_spans(spans: list[tuple[int, int, str]], normalizer) -> list[tuple[int, int, str]]:
    return [(int(s), int(e), normalizer(lbl).pii_type) for s, e, lbl in spans]


def doc_confusion(gold: list[tuple[int, int, str]], pred: list[tuple[int, int, str]]) -> dict:
    """TP/FP/FN por tipo para un documento (emparejamiento exacto de límites)."""
    gold_set = set(gold)
    pred_set = set(pred)
    tp = gold_set & pred_set
    fp = pred_set - gold_set
    fn = gold_set - pred_set

    per_type: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for _, _, label in tp:
        per_type[label]["tp"] += 1
    for _, _, label in fp:
        per_type[label]["fp"] += 1
    for _, _, label in fn:
        per_type[label]["fn"] += 1
    return {
        "tp": len(tp),
        "fp": len(fp),
        "fn": len(fn),
        "per_type": {k: dict(v) for k, v in per_type.items()},
        "exact_match": not fp and not fn,
    }


def _prf(tp: float, fp: float, fn: float) -> dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def aggregate_span_metrics(records: list[dict]) -> dict:
    """Agrega los conteos por documento en micro/macro P/R/F1 globales y por tipo.

    ``records``: lista de ``{"tp", "fp", "fn", "per_type": {...}}`` (uno por documento).
    """
    tp = sum(r["tp"] for r in records)
    fp = sum(r["fp"] for r in records)
    fn = sum(r["fn"] for r in records)

    per_type: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for record in records:
        for label, counts in (record.get("per_type") or {}).items():
            per_type[label]["tp"] += counts.get("tp", 0)
            per_type[label]["fp"] += counts.get("fp", 0)
            per_type[label]["fn"] += counts.get("fn", 0)

    micro = _prf(tp, fp, fn)
    f1_values = []
    for label, counts in per_type.items():
        prf = _prf(counts["tp"], counts["fp"], counts["fn"])
        if counts["tp"] or counts["fp"] or counts["fn"]:
            f1_values.append(prf["f1"])
    macro_f1 = float(np.mean(f1_values)) if f1_values else 0.0

    return {
        "f1_micro": micro["f1"],
        "f1_macro": macro_f1,
        "precision_micro": micro["precision"],
        "recall_micro": micro["recall"],
        "n_documents": len(records),
        "total_tp": int(tp),
        "total_fp": int(fp),
        "total_fn": int(fn),
        "per_type": {k: _prf(v["tp"], v["fp"], v["fn"]) for k, v in sorted(per_type.items())},
    }


def critical_f1(records: list[dict], critical_types: tuple[str, ...]) -> float:
    """F1 en entidades críticas (criterio de desempate)."""
    tp = fp = fn = 0
    for record in records:
        for label, counts in (record.get("per_type") or {}).items():
            if label in critical_types:
                tp += counts.get("tp", 0)
                fp += counts.get("fp", 0)
                fn += counts.get("fn", 0)
    if tp + fp + fn == 0:
        return 0.0
    return _prf(tp, fp, fn)["f1"]


def evaluate_span_documents(documents: list[dict], normalizer=None) -> tuple[list[dict], dict]:
    """Evalúa documentos ``{uid, gold_spans, pred_spans}`` y devuelve (records, agregado).

    ``normalizer`` traduce la etiqueta cruda a la taxonomía normalizada.
    Por defecto se autodetecta: etiquetas ai4privacy (mayúsculas) vs mapa (minúsculas).
    """
    def _auto(label: str):
        return normalize_mapa(label) if label.islower() else normalize_ai4(label)

    normalizer = normalizer or _auto
    records: list[dict] = []
    for doc in documents:
        gold = _normalized_spans(doc["gold_spans"], normalizer)
        pred = [  # las predicciones ya vienen con tipos normalizados
            (int(s), int(e), t) for s, e, t in doc["pred_spans"]
        ]
        record = doc_confusion(gold, pred)
        record["uid"] = doc["uid"]
        records.append(record)
    return records, aggregate_span_metrics(records)


# ---------------------------------------------------------------------------
# Métrica token-level (secundaria)
# ---------------------------------------------------------------------------
def _seq_token_prf(true_seqs: list[list[str]], pred_seqs: list[list[str]]) -> dict:
    """Micro/macro P/R/F1 sobre etiquetas BIO (equivalente a seqeval micro/macro)."""
    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    for true_seq, pred_seq in zip(true_seqs, pred_seqs):
        for true_label, pred_label in zip(true_seq, pred_seq):
            if true_label == pred_label:
                if true_label != "O":
                    tp[true_label] += 1
            else:
                if pred_label != "O":
                    fp[pred_label] += 1
                if true_label != "O":
                    fn[true_label] += 1
    labels = sorted(set(list(tp) + list(fp) + list(fn)))
    micro_tp = sum(tp.values())
    micro_fp = sum(fp.values())
    micro_fn = sum(fn.values())
    micro = _prf(micro_tp, micro_fp, micro_fn)
    per_label = {lab: _prf(tp[lab], fp[lab], fn[lab]) for lab in labels}
    macro_f1 = float(np.mean([v["f1"] for v in per_label.values()])) if per_label else 0.0
    return {
        "f1_micro": micro["f1"],
        "f1_macro": macro_f1,
        "precision_micro": micro["precision"],
        "recall_micro": micro["recall"],
        "per_label": per_label,
    }


def seqeval_token_metrics(true_seqs: list[list[str]], pred_seqs: list[list[str]]) -> dict:
    """Métricas token-level; usa seqeval si está instalado (autoridad) y si no el interno."""
    try:  # pragma: no cover - depende del entorno
        from seqeval.metrics import f1_score, precision_score, recall_score
        from seqeval.metrics import classification_report

        report = classification_report(true_seqs, pred_seqs, output_dict=True, zero_division=0)
        per_label = {
            k: {"precision": v["precision"], "recall": v["recall"], "f1": v["f1-score"], "tp": v.get("support", 0),
                "fp": 0, "fn": 0}
            for k, v in report.items() if isinstance(v, dict) and k not in ("micro avg", "macro avg", "weighted avg")
        }
        return {
            "f1_micro": float(f1_score(true_seqs, pred_seqs, average="micro", zero_division=0)),
            "f1_macro": float(f1_score(true_seqs, pred_seqs, average="macro", zero_division=0)),
            "precision_micro": float(precision_score(true_seqs, pred_seqs, average="micro", zero_division=0)),
            "recall_micro": float(recall_score(true_seqs, pred_seqs, average="micro", zero_division=0)),
            "per_label": per_label,
            "backend": "seqeval",
        }
    except Exception:  # noqa: BLE001 - seqeval ausente: se usa la implementación interna
        result = _seq_token_prf(true_seqs, pred_seqs)
        result["backend"] = "internal"
        return result


# ---------------------------------------------------------------------------
# Curvas ROC / PR binarias PII vs no-PII
# ---------------------------------------------------------------------------
def binary_roc_pr(y_true: list[int], y_score: list[float]) -> dict:
    """Curvas ROC/PR y sus áreas para el clasificador binario PII/no-PII."""
    from sklearn.metrics import auc, average_precision_score, precision_recall_curve, roc_curve

    y_true_arr = np.asarray(y_true, dtype=int)
    y_score_arr = np.asarray(y_score, dtype=float)
    if y_true_arr.size == 0 or len(set(y_true_arr.tolist())) < 2:
        return {"available": False, "reason": "una sola clase presente en las etiquetas"}

    fpr, tpr, _ = roc_curve(y_true_arr, y_score_arr)
    roc_auc = float(auc(fpr, tpr))
    precision, recall, _ = precision_recall_curve(y_true_arr, y_score_arr)
    ap = float(average_precision_score(y_true_arr, y_score_arr))
    return {
        "available": True,
        "roc": {"fpr": fpr.tolist(), "tpr": tpr.tolist(), "auc": roc_auc},
        "pr": {"precision": precision.tolist(), "recall": recall.tolist(), "average_precision": ap},
    }


# ---------------------------------------------------------------------------
# Pruebas estadísticas
# ---------------------------------------------------------------------------
def mcnemar_test(outcomes_a: list[bool], outcomes_b: list[bool]) -> dict:
    """McNemar exacto sobre resultados emparejados por documento."""
    from scipy.stats import binomtest

    if len(outcomes_a) != len(outcomes_b):
        raise ValueError("McNemar requiere listas emparejadas del mismo tamaño")
    b = sum(1 for a, o in zip(outcomes_a, outcomes_b) if a and not o)
    c = sum(1 for a, o in zip(outcomes_a, outcomes_b) if o and not a)
    n = b + c
    if n == 0:
        return {"statistic": 0.0, "p_value": 1.0, "n_pairs": len(outcomes_a), "b": 0, "c": 0,
                "significant_0.05": False}
    p_value = float(binomtest(min(b, c), n, 0.5).pvalue)
    statistic = float((abs(b - c) - 1) ** 2 / n) if n else 0.0  # corrección de continuidad
    return {
        "statistic": statistic,
        "p_value": p_value,
        "n_pairs": len(outcomes_a),
        "b": int(b),
        "c": int(c),
        "significant_0.05": p_value < 0.05,
    }


def bootstrap_f1(records: list[dict], n_resamples: int = 1000, seed: int = 42) -> dict:
    """IC 95 % del F1-micro por bootstrap sobre documentos (con reemplazo)."""
    if not records:
        return {"available": False, "reason": "sin predicciones por documento"}

    rng = np.random.default_rng(seed)
    tp = np.array([r["tp"] for r in records], dtype=float)
    fp = np.array([r["fp"] for r in records], dtype=float)
    fn = np.array([r["fn"] for r in records], dtype=float)
    n = len(records)

    distribution: list[float] = []
    for _ in range(n_resamples):
        idx = rng.integers(0, n, n)
        s_tp, s_fp, s_fn = tp[idx].sum(), fp[idx].sum(), fn[idx].sum()
        denom = 2 * s_tp + s_fp + s_fn
        distribution.append(float(2 * s_tp / denom) if denom > 0 else 0.0)

    arr = np.asarray(distribution)
    return {
        "available": True,
        "n_resamples": n_resamples,
        "seed": seed,
        "mean": float(arr.mean()),
        "ci_lower": float(np.percentile(arr, 2.5)),
        "ci_upper": float(np.percentile(arr, 97.5)),
        "distribution": distribution,
    }


def ci95(values: list[float]) -> dict:
    """Media, desviación y IC 95 % (t de Student) de una lista de observaciones por fold."""
    from scipy import stats

    arr = np.asarray([v for v in values if v is not None], dtype=float)
    if arr.size == 0:
        return {"mean": None, "std": None, "ci_lower": None, "ci_upper": None, "n": 0}
    if arr.size == 1:
        return {"mean": float(arr[0]), "std": 0.0, "ci_lower": float(arr[0]), "ci_upper": float(arr[0]), "n": 1}
    mean = float(arr.mean())
    sem = float(stats.sem(arr))
    half = sem * float(stats.t.ppf(0.975, arr.size - 1))
    return {
        "mean": mean,
        "std": float(arr.std(ddof=1)),
        "ci_lower": mean - half,
        "ci_upper": mean + half,
        "n": int(arr.size),
    }
