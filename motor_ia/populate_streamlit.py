"""Ensambla las vistas que consumen las pestañas de Streamlit a partir de los JSON reales.

Esta es la ÚNICA pieza que produce gráficos derivados y el puente de compatibilidad con los
artefactos heredados. NO ejecuta entrenamiento ni evaluación de modelos.

Salidas
-------
- ``results/plots/confusion_matrix_<modelo>.png`` y ``roc_pr_<modelo>.png`` (600 DPI).
- ``results/selection_report.md``: hiperparámetros por Optuna + razonamiento de selección.
- ``artifacts/metrics.json`` / ``artifacts/cv_results.json``: puente para el esqueleto
  original del Prompt 1 (rutas de ``settings.metrics_path`` / ``settings.cv_results_path``).

Uso::

    python populate_streamlit.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import dashboard_figures, paths, plotting, results_io  # noqa: E402
from pipeline.model_specs import MODEL_ORDER, get_spec  # noqa: E402

logger = logging.getLogger("populate_streamlit")


def _read(filename: str, default):
    return results_io.read_json(paths.result_path(filename), default)


def render_model_plots() -> list[str]:
    """Genera las figuras por modelo a partir de los datos token-level persistidos."""
    created: list[str] = []
    for model_name in MODEL_ORDER:
        confusion = _read(f"confusion/{model_name}.json", None)
        if confusion and confusion.get("available"):
            matrix = np.asarray(confusion["matrix"], dtype=int)
            path = plotting.confusion_matrix_heatmap(
                matrix, confusion["labels"],
                path=paths.PLOTS_DIR / f"confusion_matrix_{model_name}.png",
                title=f"Matriz de confusión token-level · {model_name} (test reservado)",
            )
            created.append(path)
        curves = _read(f"curves/{model_name}.json", None)
        if curves and curves.get("available"):
            path = plotting.pr_roc_curves(
                curves, curves,
                path=paths.PLOTS_DIR / f"roc_pr_{model_name}.png",
                title=f"ROC / PR · PII vs no-PII · {model_name} (test reservado)",
            )
            created.append(path)
    return created


def write_selection_report() -> Path:
    """Documenta hiperparámetros de Optuna y el razonamiento de la selección final."""
    comparison = _read(results_io.MODEL_COMPARISON, {}) or {}
    model_metrics = _read(results_io.MODEL_METRICS, {}) or {}
    rows = comparison.get("rows", [])
    best = comparison.get("best_model")

    lines = [
        "# Selección del mejor modelo · DLP-lite (motor de IA)",
        "",
        "Criterio principal: **mayor F1-macro medio en validación cruzada anidada (5×3) sobre "
        "ai4privacy (es)**. Desempate: **mayor F1 en entidades críticas** (DNI/NIE, IBAN/cuenta, "
        "credenciales, tarjeta). El F1 en `piimb/mapa-eur-lex-pii` es solo informativo.",
        "",
        f"## Modelo seleccionado: **{best or 'pendiente'}**",
        "",
        "| # | Modelo | Tipo | F1-macro CV | ± desv. | IC95 | F1 crítico | Test reservado | Externo (mapa) |",
        "|---|--------|------|-------------|---------|------|------------|----------------|----------------|",
    ]
    for row in rows:
        ci = row.get("f1_macro_ci") or [None, None]
        lines.append(
            f"| {row.get('rank')} | {row.get('model')} | {row.get('kind')} | "
            f"{_fmt(row.get('f1_macro'))} | {_fmt(row.get('f1_macro_std'))} | "
            f"[{_fmt(ci[0])}, {_fmt(ci[1])}] | {_fmt(row.get('critical_f1'))} | "
            f"{_fmt(row.get('test_f1_macro'))} | {_fmt(row.get('external_f1_macro'))} |"
        )

    lines += ["", "## Hiperparámetros elegidos por Optuna", ""]
    for model_name in MODEL_ORDER:
        entry = (model_metrics.get("models") or {}).get(model_name)
        if not entry:
            continue
        spec = get_spec(model_name)
        lines.append(f"### {model_name} (sub-tarea {spec.subtask}, {spec.kind})")
        lines.append(f"- HF id: `{entry.get('hf_id')}`")
        lines.append(f"- Mejores hiperparámetros: `{json.dumps(entry.get('best_hyperparameters') or {}, ensure_ascii=False)}`")
        lines.append("")

    lines += [
        "## Limitaciones de los datos (obligatorio)",
        "",
        "1. **ai4privacy/pii-masking-400k es SINTÉTICO** (\"generated using proprietary "
        "algorithms\"). Se acepta como base de entrenamiento porque es el único corpus con "
        "cobertura amplia de tipos PII en español.",
        "2. **piimb/mapa-eur-lex-pii es texto legal real** pero con proyección por LLM para la "
        "versión española; contiene solo 2 documentos es y no incluye DNI, NIE, IBAN, "
        "contraseñas ni tarjetas.",
        "3. **Las métricas en mapa-eur-lex-pii NO son comparables** con las de ai4privacy: las "
        "distribuciones de entidades y las definiciones de tipos son distintas.",
        "",
    ]
    path = paths.RESULTS_DIR / "selection_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _fmt(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.4f}"
    except (TypeError, ValueError):
        return str(value)


def write_legacy_artifacts() -> list[Path]:
    """Puente para el esqueleto original (settings.metrics_path / cv_results_path)."""
    model_metrics = _read(results_io.MODEL_METRICS, {}) or {}
    cv_results = _read(results_io.CV_RESULTS, {}) or {}

    rows = []
    for model_name in MODEL_ORDER:
        entry = (model_metrics.get("models") or {}).get(model_name)
        if not entry:
            continue
        cv = entry.get("cv") or {}
        reserved = entry.get("reserved_test") or {}
        rows.append({
            "nombre": model_name,
            "f1": (cv.get("f1_macro") or {}).get("mean"),
            "precision": reserved.get("precision_micro"),
            "recall": reserved.get("recall_micro"),
            "estado": entry.get("status", "completed"),
            "f1_externo": (entry.get("external") or {}).get("f1_macro"),
        })

    metrics_path = paths.ARTIFACTS_DIR / "metrics.json"
    cv_path = paths.ARTIFACTS_DIR / "cv_results.json"
    results_io.write_json(metrics_path, {"generated_at": results_io.now_iso(), "models": rows})
    results_io.write_json(cv_path, cv_results)
    return [metrics_path, cv_path]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    paths.ensure_dirs()

    plots = render_model_plots()
    dashboard = dashboard_figures.build_all()
    report = write_selection_report()
    artifacts = write_legacy_artifacts()

    print(f"Figuras por modelo generadas : {len(plots)}")
    print(f"Figuras del dashboard (600 DPI): {len(dashboard)}")
    print(f"Reporte de selección         : {paths.rel(report)}")
    for artifact in artifacts:
        print(f"Puente de artefactos         : {paths.rel(artifact)}")
    print(json.dumps({"ok": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
