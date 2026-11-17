"""Evaluación final, pruebas estadísticas y selección del mejor modelo.

Flujo
-----
1. Lee ``results/cv_results.json`` (producido por ``train_all_models.py``).
2. Para cada modelo entrenado:
   - (opcionalmente) reentrena sobre todo el pool de CV con los mejores hiperparámetros
     (``--refit``, por defecto activado);
   - evalúa el **test reservado** de ai4privacy (15 %, nunca visto en la CV);
   - evalúa el **test externo** ``piimb/mapa-eur-lex-pii`` (es), restringido a los tipos
     evaluables y advirtiendo de los tipos ausentes;
   - calcula la matriz de confusión token-level y las curvas ROC/PR (modelos neuronales).
3. Pruebas estadísticas: McLean (``McNemar``) por pares y bootstrap (1000 remuestreos,
   semilla 42) para el IC 95 % del F1.
4. Selección: mayor F1-macro en CV; desempate por F1 en entidades críticas.
5. Promueve el ganador **moviendo** (no copiando) sus pesos a ``production_model/`` (única
   copia física); ``best_model/`` queda como enlace y ``langflow_export/`` solo con notas.
   Escribe ``results/model_registry.json``.

Uso::

    python evaluate_and_select.py
    python evaluate_and_select.py --no-refit --max-rows 6000 --epochs-cap 3
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import data as data_mod  # noqa: E402
from pipeline import modeling, nested_cv, paths, plotting, registry, results_io  # noqa: E402
from pipeline.labels import MAPA_NON_EVALUABLE_TYPES, NOT_IN_MAPA_TYPES, normalize_mapa  # noqa: E402
from pipeline.metrics import binary_roc_pr, mcnemar_test  # noqa: E402
from pipeline.model_specs import MODEL_ORDER, get_spec  # noqa: E402

logger = logging.getLogger("evaluate_and_select")


# ---------------------------------------------------------------------------
# Utilidades de datos
# ---------------------------------------------------------------------------
def _records_from_split(dataset) -> list[dict]:
    return [
        {
            "uid": str(row["uid"]),
            "source_text": row["source_text"],
            "span_starts": list(row["span_starts"]),
            "span_ends": list(row["span_ends"]),
            "span_labels": list(row["span_labels"]),
        }
        for row in dataset
    ]


def _mapa_evaluable_records() -> list[dict]:
    """Documentos españoles de mapa con solo los tipos evaluables (el resto se documenta)."""
    records = data_mod.load_mapa_spanish()
    out: list[dict] = []
    for rec in records:
        kept = [
            (s, e, lbl)
            for s, e, lbl in zip(rec["span_starts"], rec["span_ends"], rec["span_labels"])
            if normalize_mapa(lbl).pii_type not in MAPA_NON_EVALUABLE_TYPES
        ]
        out.append(
            {
                "uid": str(rec["uid"]),
                "source_text": rec["source_text"],
                "span_starts": [k[0] for k in kept],
                "span_ends": [k[1] for k in kept],
                "span_labels": [k[2] for k in kept],
            }
        )
    return out


# ---------------------------------------------------------------------------
# Artefactos token-level
# ---------------------------------------------------------------------------
def _token_artifacts(raw_predictions: list[dict]) -> tuple[dict, dict]:
    labels = sorted({tag for p in raw_predictions for tag in (p["gold_bio"] + p["pred_bio"]) if tag})
    if not labels:
        unavailable = {"available": False, "reason": "sin etiquetas BIO"}
        return unavailable, dict(unavailable)
    index = {label: i for i, label in enumerate(labels)}
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    y_true, y_score = [], []
    for pred in raw_predictions:
        for gold_tag, pred_tag, prob in zip(pred["gold_bio"], pred["pred_bio"], pred["pii_prob"]):
            matrix[index[gold_tag]][index[pred_tag]] += 1
            y_true.append(0 if gold_tag == "O" else 1)
            y_score.append(float(prob))
    confusion = {"available": True, "labels": labels, "matrix": matrix.tolist()}
    roc_pr = binary_roc_pr(y_true, y_score)
    return confusion, roc_pr


def _span_metrics_block(metrics: dict) -> dict:
    return {
        "f1_macro": metrics["f1_macro"],
        "f1_micro": metrics["f1_micro"],
        "precision_micro": metrics["precision_micro"],
        "recall_micro": metrics["recall_micro"],
        "critical_f1": metrics["critical_f1"],
        "n_documents": metrics["n_documents"],
        "per_type": metrics["per_type"],
        "token_f1_macro": metrics.get("token_f1_macro"),
        "token_f1_micro": metrics.get("token_f1_micro"),
        "token_backend": metrics.get("token_backend"),
    }


# ---------------------------------------------------------------------------
# Evaluación por modelo
# ---------------------------------------------------------------------------
def _locate_model_dir(model_name: str, refit: bool, max_rows: int | None, epochs_cap: int | None, seed: int) -> str:
    """Devuelve el directorio del modelo a evaluar (reentrenado o mejor fold externo)."""
    if refit:
        info = nested_cv.refit_on_pool(model_name, seed=seed, max_rows=max_rows,
                                       epochs_cap=epochs_cap, reuse_existing=True)
        return info["model_dir"]

    cv = results_io.read_json(paths.result_path(results_io.CV_RESULTS), {}) or {}
    folds = ((cv.get("models") or {}).get(model_name) or {}).get("folds") or []
    folds = [f for f in folds if f.get("f1_macro") is not None]
    if not folds:
        raise RuntimeError(f"{model_name}: no hay folds de CV para localizar un checkpoint.")
    best_fold = max(folds, key=lambda f: f["f1_macro"])["fold"]
    return str(paths.CHECKPOINTS_DIR / model_name / f"fold_{best_fold}")


def evaluate_model(model_name: str, reserved_records: list[dict], mapa_records: list[dict],
                   model_dir: str) -> dict:
    spec = get_spec(model_name)
    model, tokenizer, id2label = registry.load_model_for_inference(model_dir)

    # --- test reservado (ai4privacy 15 %) -----------------------------------
    raw_predictions = None
    if not spec.is_hybrid:
        inferred = data_mod.tokenize_records(reserved_records, tokenizer)
        raw_predictions = modeling.decode_predictions(
            modeling.InferencePredictor(model, tokenizer), inferred, tokenizer,
            nested_cv.MAX_LENGTH, id2label,
        )

    reserved = nested_cv.evaluate_with_model(
        spec, model, tokenizer, id2label, reserved_records, raw_predictions=raw_predictions
    )

    # --- test externo (mapa, tipos evaluables) ------------------------------
    external = nested_cv.evaluate_with_model(
        spec, model, tokenizer, id2label, mapa_records, normalizer=normalize_mapa
    )

    confusion, roc_pr = ({"available": False, "reason": "modelo híbrido: sin etiquetas BIO por token"},
                         {"available": False, "reason": "modelo híbrido: sin probabilidad por token"})
    if raw_predictions is not None:
        confusion, roc_pr = _token_artifacts(raw_predictions)

    return {
        "spec": spec,
        "reserved": reserved,
        "external": external,
        "confusion": confusion,
        "roc_pr": roc_pr,
    }


# ---------------------------------------------------------------------------
# Estadística
# ---------------------------------------------------------------------------
def _outcomes_by_uid(model_name: str) -> dict[str, bool]:
    return {str(r["uid"]): bool(r.get("exact_match")) for r in results_io.load_fold_predictions(model_name)}


def build_statistical_tests(models: list[str]) -> dict:
    outcomes = {name: _outcomes_by_uid(name) for name in models}
    mcnemar_rows: list[dict] = []
    for i, a in enumerate(models):
        for b in models[i + 1:]:
            common = sorted(set(outcomes[a]) & set(outcomes[b]))
            if not common:
                continue
            result = mcnemar_test([outcomes[a][u] for u in common], [outcomes[b][u] for u in common])
            mcnemar_rows.append({
                "model_a": a, "model_b": b, "n_documents": len(common),
                "b": result["b"], "c": result["c"], "p_value": result["p_value"],
                "significant_0.05": result["significant_0.05"],
            })
    bootstrap = {name: nested_cv.bootstrap_for_model(name) for name in models}
    return {
        "method": "McNemar exacto por documento (acierto = todos los spans del documento correctos)",
        "mcnemar": mcnemar_rows,
        "bootstrap": bootstrap,
        "bootstrap_settings": {"n_resamples": 1000, "seed": 42},
    }


# ---------------------------------------------------------------------------
# Exportación de tablas
# ---------------------------------------------------------------------------
def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refit", dest="refit", action="store_true", default=True,
                        help="Reentrenar sobre todo el pool de CV (por defecto).")
    parser.add_argument("--no-refit", dest="refit", action="store_false",
                        help="Usar el checkpoint del mejor fold externo (más rápido).")
    parser.add_argument("--max-rows", type=int, default=None, help="Submuestreo del pool (coherente con el entrenamiento).")
    parser.add_argument("--epochs-cap", type=int, default=None, help="Tope de épocas en el reentrenamiento.")
    parser.add_argument("--seed", type=int, default=nested_cv.SEED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    paths.ensure_dirs()
    results_io.initialize_results(list(MODEL_ORDER))

    cv = results_io.read_json(paths.result_path(results_io.CV_RESULTS), {}) or {}
    trained = [m for m in MODEL_ORDER if ((cv.get("models") or {}).get(m) or {}).get("summary")]
    if not trained:
        raise SystemExit("No hay modelos con CV completada. Ejecuta primero train_all_models.py --model ...")

    reserved_records = _records_from_split(data_mod.load_reserved_test())
    mapa_records = _mapa_evaluable_records()
    print(f"Modelos con CV: {trained}")
    print(f"Test reservado ai4privacy: {len(reserved_records)} documentos · "
          f"Test externo mapa (evaluable): {len(mapa_records)} documentos")

    for model_name in trained:
        logger.info("Evaluando %s ...", model_name)
        model_dir = _locate_model_dir(model_name, args.refit, args.max_rows, args.epochs_cap, args.seed)
        logger.info("%s · modelo: %s", model_name, paths.rel(model_dir))
        evaluation = evaluate_model(model_name, reserved_records, mapa_records, model_dir)

        spec = evaluation["spec"]
        cv_block = ((cv.get("models") or {}).get(model_name) or {}).get("summary") or {}
        best_cv_fold = max(
            (((cv.get("models") or {}).get(model_name) or {}).get("folds") or [{"best_params": {}}]),
            key=lambda f: f.get("f1_macro") or 0.0,
        )
        entry = {
            "model": model_name,
            "subtask": spec.subtask,
            "kind": spec.kind,
            "hf_id": spec.hf_id,
            "status": "completed",
            "cv": cv_block,
            "best_hyperparameters": best_cv_fold.get("best_params", {}),
            "reserved_test": _span_metrics_block(evaluation["reserved"]["metrics"]),
            "external": _span_metrics_block(evaluation["external"]["metrics"]),
            "evaluated_at": results_io.now_iso(),
            "model_dir": paths.rel(model_dir),
        }
        results_io.set_model_metrics(model_name, entry)
        results_io.set_external_eval(model_name, {
            "model": model_name,
            "metrics": _span_metrics_block(evaluation["external"]["metrics"]),
            "evaluable_types": sorted({
                normalize_mapa(lbl).pii_type
                for rec in mapa_records for lbl in rec["span_labels"]
            }),
            "non_evaluable_types": sorted(MAPA_NON_EVALUABLE_TYPES),
            "absent_types_not_in_dataset": list(NOT_IN_MAPA_TYPES),
        })
        results_io.write_json(paths.RESULTS_DIR / "confusion" / f"{model_name}.json", evaluation["confusion"])
        results_io.write_json(paths.RESULTS_DIR / "curves" / f"{model_name}.json", evaluation["roc_pr"])
        print(f"  {model_name}: CV F1-macro={cv_block.get('f1_macro', {}).get('mean')} · "
              f"test reservado F1-macro={entry['reserved_test']['f1_macro']:.4f} · "
              f"externo F1-macro={entry['external']['f1_macro']:.4f}")

    # -------------------------------------------------------------- selección
    model_metrics = results_io.read_json(paths.result_path(results_io.MODEL_METRICS), {}) or {}
    best, rows = registry.select_best_from_metrics(model_metrics)
    results_io.set_comparison_rows(rows, best_model=best)

    tests = build_statistical_tests(trained)
    results_io.set_statistical_tests(tests)

    _write_csv(paths.EXPORTS_DIR / "model_comparison.csv", rows)
    fold_rows = []
    for model_name in trained:
        for fold in ((cv.get("models") or {}).get(model_name) or {}).get("folds", []):
            fold_rows.append({
                "model": model_name, "fold": fold.get("fold"), "f1_macro": fold.get("f1_macro"),
                "f1_micro": fold.get("f1_micro"), "critical_f1": fold.get("critical_f1"),
                "n_train": fold.get("n_train"), "n_val": fold.get("n_val"),
                "n_trials": fold.get("n_trials"), "seconds": fold.get("seconds"),
            })
    _write_csv(paths.EXPORTS_DIR / "cv_folds.csv", fold_rows)

    # ------------------------------------------------------------- promoción
    if best:
        best_entry = (model_metrics.get("models") or {}).get(best) or {}
        source_dir = str(paths.MOTOR_IA_ROOT / best_entry.get("model_dir", ""))
        metric_summary = {
            "f1_macro": ((best_entry.get("cv") or {}).get("f1_macro") or {}).get("mean"),
            "critical_f1": ((best_entry.get("cv") or {}).get("critical_f1") or {}).get("mean"),
            "external_f1_macro": (best_entry.get("external") or {}).get("f1_macro"),
        }
        registry.promote_best(best, source_dir, metric_summary)
        print("-" * 78)
        print(f"MEJOR MODELO: {best}  (F1-macro CV={metric_summary['f1_macro']}, "
              f"crítico={metric_summary['critical_f1']})")
        print("  pesos MOVIDOS a production_model/ (única copia) · best_model/ por enlace · notas en langflow_export/.")

    plotting.cv_folds_bar({n: (b or {}).get("folds") or [] for n, b in (cv.get("models") or {}).items()})
    plotting.bootstrap_distribution({k: v.get("distribution", []) for k, v in tests["bootstrap"].items()})
    print(json.dumps({"model_comparison": "motor_ia/results/model_comparison.json",
                      "statistical_tests": "motor_ia/results/statistical_tests.json"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
