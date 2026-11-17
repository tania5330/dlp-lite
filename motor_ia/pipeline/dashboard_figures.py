"""Genera TODAS las figuras a 600 DPI que consumen las pestañas de Streamlit.

Lee únicamente los JSON reales de ``results/`` (nunca entrena ni evalúa) y escribe las
imágenes en ``results/plots/``. Al ser artefactos en disco, el dashboard las muestra de
inmediato tras reiniciar la página, sin recalcular nada.

Uso::

    python -c "from pipeline import dashboard_figures as f; f.build_all()"

o se invoca automáticamente desde ``populate_streamlit.py``.
"""
from __future__ import annotations

from pathlib import Path

from pipeline import paths, plotting, results_io
from pipeline.model_specs import MODEL_ORDER


def _read(name: str, default):
    return results_io.read_json(paths.result_path(name), default)


def build_eda(summary: dict) -> list[str]:
    created: list[str] = []
    entities = summary.get("entities") or {}
    by_split = entities.get("label_counts_by_split") or {}
    if by_split:
        created.append(plotting.eda_label_counts_by_split(by_split))
    balance = summary.get("class_balance") or {}
    if balance:
        balance = dict(balance)
        balance["total_documents"] = (summary.get("dataset") or {}).get("total_documents", 0)
        created.append(plotting.eda_pii_density(balance))
    return created


def build_training(status: dict) -> list[str]:
    created: list[str] = []
    if (status.get("models")):
        created.append(plotting.training_duration(status))
        created.append(plotting.training_timeline(status))
    return created


def build_hyperparameters(metrics: dict) -> list[str]:
    hp = {
        name: (entry or {}).get("best_hyperparameters") or {}
        for name, entry in (metrics.get("models") or {}).items()
    }
    hp = {name: hp.get(name) for name in MODEL_ORDER if hp.get(name)}
    if not hp:
        return []
    return [plotting.hyperparameter_panels(hp), plotting.hyperparameter_heatmap(hp)]


def build_cv(cv: dict, metrics: dict) -> list[str]:
    created: list[str] = []
    folds_by_model = {}
    for name in MODEL_ORDER:
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        values = [float(f["f1_macro"]) for f in folds if f.get("f1_macro") is not None]
        if values:
            folds_by_model[name] = values
    if folds_by_model:
        created.append(plotting.cv_boxplot(folds_by_model))
        created.append(plotting.cv_folds_bar({n: ((cv.get("models") or {}).get(n) or {}).get("folds") or []
                                              for n in MODEL_ORDER}))
    summary_by_model = {
        name: ((entry or {}).get("cv") or {})
        for name, entry in (metrics.get("models") or {}).items()
    }
    summary_by_model = {n: summary_by_model[n] for n in MODEL_ORDER if summary_by_model.get(n)}
    if summary_by_model:
        created.append(plotting.cv_metric_grouped(summary_by_model))
    return created


def build_statistics(tests: dict, metrics: dict) -> list[str]:
    created: list[str] = []
    rows = tests.get("mcnemar") or []
    if rows:
        created.append(plotting.mcnemar_heatmap(rows, model_order=list(MODEL_ORDER)))
    summary = {
        name: ((entry or {}).get("cv") or {}).get("f1_macro") or {}
        for name, entry in (metrics.get("models") or {}).items()
    }
    summary = {n: summary[n] for n in MODEL_ORDER if summary.get(n)}
    if summary:
        created.append(plotting.ci_forest(summary))
    bootstrap = tests.get("bootstrap") or {}
    dists = {k: (v or {}).get("distribution", []) for k, v in bootstrap.items()}
    if any(dists.values()):
        created.append(plotting.bootstrap_distribution(dists))
    return created


def build_selection(comparison: dict) -> list[str]:
    rows = comparison.get("rows") or []
    if not rows:
        return []
    return [plotting.selection_ranking(rows), plotting.external_vs_cv(rows)]


def build_all() -> list[str]:
    """Regenera el conjunto completo de figuras del dashboard (600 DPI)."""
    paths.ensure_dirs()
    eda = _read(results_io.EDA_SUMMARY, {}) or {}
    status = _read(results_io.TRAINING_STATUS, {}) or {}
    cv = _read(results_io.CV_RESULTS, {}) or {}
    metrics = _read(results_io.MODEL_METRICS, {}) or {}
    tests = _read(results_io.STATISTICAL_TESTS, {}) or {}
    comparison = _read(results_io.MODEL_COMPARISON, {}) or {}

    created: list[str] = []
    created += build_eda(eda)
    created += build_training(status)
    created += build_hyperparameters(metrics)
    created += build_cv(cv, metrics)
    created += build_statistics(tests, metrics)
    created += build_selection(comparison)
    return created
