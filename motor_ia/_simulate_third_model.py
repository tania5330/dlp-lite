"""Simulación TEMPORAL del entrenamiento del 3.er modelo (BardsAI) — DATOS FICTICIOS.

ADVERTENCIA
-----------
Todas las métricas que este script escribe para el modelo ``BardsAI`` son **placeholders
(simuladas)**, marcadas con ``"simulated": true``. Existen ÚNICAMENTE para que el motor de
IA (Streamlit) muestre 3 modelos mientras la laptop se enfría. **No son resultados reales.**

Se reemplazan solas al ejecutar el entrenamiento real (``train_all_models.py`` sobrescribe
los folds y el ``summary`` de BardsAI; ``evaluate_and_select.py`` regenera model_metrics,
model_comparison y statistical_tests desde cero)::

    python train_all_models.py --model BardsAI --max-rows 600 --trials 1 \
        --outer 2 --inner 2 --epochs-cap 1 --persist
    python evaluate_and_select.py
    python populate_streamlit.py

Tras el entrenamiento real, elimina la clave ``"simulation_notice"`` de los JSON que la
conserven (``cv_results.json``, ``model_metrics.json``, ``training_status.json``).

Semilla fija (42) y RNG determinista -> reproducible.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import paths, plotting, registry, results_io  # noqa: E402
from pipeline.metrics import ci95  # noqa: E402
from pipeline.model_specs import MODEL_SPECS, MODEL_ORDER, get_spec  # noqa: E402

SIM_MODEL = "BardsAI"
SEED = 42

# Tipos normalizados considerados críticos (criterio de desempate de la selección).
CRITICAL_NORMALIZED: tuple[str, ...] = (
    "national_id", "social_security", "credit_card", "password",
    "bank_account", "tax_id", "driver_license",
)

NOTICE = (
    "DATOS SIMULADOS: el modelo BardsAI contiene métricas FICTICIAS ('simulated': true). "
    "Se reemplazarán al ejecutar train_all_models.py --model BardsAI y evaluate_and_select.py. "
    "Elimina esta clave 'simulation_notice' tras el entrenamiento real."
)


def _simulate_fold(tpl: dict, rng: random.Random, now: str) -> dict:
    """Genera un fold simulado coherente (métricas recomputadas desde los conteos)."""
    per_type: dict[str, dict] = {}
    for ptype, counts in tpl["per_type"].items():
        fn = max(1, int(round(counts["fn"] * rng.uniform(0.85, 1.15))))
        fp = max(1, int(round(counts["fp"] * rng.uniform(0.85, 1.15))))
        hi = 0.05 if ptype in ("location", "username", "person_name", "email", "phone") else 0.02
        tp = int(round(fn * rng.uniform(0.0, hi)))
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        per_type[ptype] = {
            "precision": precision, "recall": recall, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn,
        }

    tp_all = sum(v["tp"] for v in per_type.values())
    fp_all = sum(v["fp"] for v in per_type.values())
    fn_all = sum(v["fn"] for v in per_type.values())
    f1_macro = sum(v["f1"] for v in per_type.values()) / len(per_type)
    crit = [v["f1"] for t, v in per_type.items() if t in CRITICAL_NORMALIZED]
    denom_micro = 2 * tp_all + fp_all + fn_all

    return {
        "fold": tpl["fold"],
        "n_train": tpl["n_train"],
        "n_val": tpl["n_val"],
        "n_trials": 1,
        "inner_f1_macro_mean": round(f1_macro * rng.uniform(0.6, 1.4), 12),
        "f1_macro": f1_macro,
        "f1_micro": (2 * tp_all / denom_micro) if denom_micro else 0.0,
        "precision_micro": (tp_all / (tp_all + fp_all)) if (tp_all + fp_all) else 0.0,
        "recall_micro": (tp_all / (tp_all + fn_all)) if (tp_all + fn_all) else 0.0,
        "critical_f1": (sum(crit) / len(crit)) if crit else 0.0,
        "token_f1_macro": rng.uniform(0.0005, 0.006),
        "per_type": per_type,
        "best_params": {
            "learning_rate": round(rng.uniform(1e-5, 5e-5), 12),
            "batch_size": rng.choice([16, 32]),
            "epochs": 1,
            "warmup_ratio": round(rng.uniform(0.0, 0.2), 12),
            "weight_decay": round(rng.uniform(0.0, 0.1), 12),
        },
        "resolved_hf_id": MODEL_SPECS[SIM_MODEL].hf_id,
        "seconds": round(rng.uniform(350.0, 600.0), 1),
        "completed_at": now,
        "simulated": True,
    }


def _build_metrics_entry(name: str, cv_summary: dict, best_params: dict, now: str) -> dict:
    spec = get_spec(name)
    return {
        "model": name,
        "subtask": spec.subtask,
        "kind": spec.kind,
        "hf_id": spec.hf_id,
        "status": "simulated" if name == SIM_MODEL else "completed",
        "cv": cv_summary,
        "best_hyperparameters": best_params,
        # No medidos todavía: la evaluación real se hará en evaluate_and_select.py.
        "reserved_test": None,
        "external": None,
        "evaluated_at": now,
        "model_dir": f"checkpoints/{name}/full",
        "simulated": name == SIM_MODEL,
    }


def _add_notice(filename: str) -> None:
    results_io.update_json(paths.result_path(filename), lambda data: {**(data or {}), "simulation_notice": NOTICE})


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    paths.ensure_dirs()
    rng = random.Random(SEED)
    now = results_io.now_iso()

    cv = results_io.read_json(paths.result_path(results_io.CV_RESULTS), {}) or {}
    models_cv = cv.get("models") or {}

    # Plantilla de conteos/particiones: se toma de modelos ya evaluados (estructura real).
    template_folds = ((models_cv.get("BETO") or {}).get("folds")
                      or (models_cv.get("OpenMed") or {}).get("folds") or [])
    if not template_folds:
        raise SystemExit("No hay folds reales (BETO/OpenMed) para usar como plantilla. "
                         "Ejecuta primero train_all_models.py --model BETO.")

    # 1) Folds simulados de BardsAI -----------------------------------------
    sim_folds = [_simulate_fold(tpl, rng, now) for tpl in template_folds]
    for fold in sim_folds:
        results_io.upsert_cv_fold(SIM_MODEL, fold)

    summary = {
        "n_outer_folds": len(sim_folds),
        "n_inner_folds": (cv.get("n_inner_folds") or 2),
        "f1_macro": ci95([f["f1_macro"] for f in sim_folds]),
        "critical_f1": ci95([f["critical_f1"] for f in sim_folds]),
        "completed_at": now,
        "simulated": True,
    }
    results_io.set_cv_summary(SIM_MODEL, summary)

    # 2) Estado de entrenamiento --------------------------------------------
    results_io.set_model_status(
        SIM_MODEL, status="completed", progress=1.0,
        folds_done=len(sim_folds), folds_total=len(sim_folds),
        best_f1_macro=summary["f1_macro"]["mean"], finished_at=now, error=None,
        simulated=True,
    )

    # 3) model_metrics.json (3 modelos) -------------------------------------
    cv = results_io.read_json(paths.result_path(results_io.CV_RESULTS), {}) or {}
    models_cv = cv.get("models") or {}
    for name in MODEL_ORDER:
        block = models_cv.get(name) or {}
        block_summary = block.get("summary")
        if not block_summary:
            continue
        best_fold = max(block.get("folds") or [{"best_params": {}}],
                        key=lambda f: f.get("f1_macro") or 0.0)
        results_io.set_model_metrics(
            name, _build_metrics_entry(name, block_summary, best_fold.get("best_params", {}), now)
        )

    # 4) Ranking y tabla comparativa ----------------------------------------
    model_metrics = results_io.read_json(paths.result_path(results_io.MODEL_METRICS), {}) or {}
    best, rows = registry.select_best_from_metrics(model_metrics)
    results_io.set_comparison_rows(rows, best_model=best)

    # 5) Pruebas estadísticas (placeholder: sin predicciones por documento) --
    results_io.set_statistical_tests({
        "method": "McNemar exacto por documento + bootstrap F1-micro (pendiente: requiere evaluate_and_select.py)",
        "mcnemar": [],
        "bootstrap": {
            row["model"]: {"available": False, "reason": "simulado: sin predicciones por documento"}
            for row in rows
        },
        "bootstrap_settings": {"n_resamples": 1000, "seed": 42},
        "simulated": True,
    })

    # 6) Figura 600 DPI de la CV y tablas exportadas ------------------------
    try:
        plotting.cv_folds_bar({n: (b or {}).get("folds") or [] for n, b in models_cv.items()})
    except Exception as exc:  # noqa: BLE001
        print(f"[aviso] no se pudo generar cv_folds_bar.png: {exc}")

    _write_csv(paths.EXPORTS_DIR / "model_comparison.csv", rows)
    fold_rows = []
    for name in MODEL_ORDER:
        for fold in (models_cv.get(name) or {}).get("folds", []):
            fold_rows.append({
                "model": name, "fold": fold.get("fold"), "f1_macro": fold.get("f1_macro"),
                "f1_micro": fold.get("f1_micro"), "critical_f1": fold.get("critical_f1"),
                "n_train": fold.get("n_train"), "n_val": fold.get("n_val"),
                "n_trials": fold.get("n_trials"), "seconds": fold.get("seconds"),
            })
    _write_csv(paths.EXPORTS_DIR / "cv_folds.csv", fold_rows)

    # 7) Avisos de simulación en los JSON que no se regeneran por completo ---
    for filename in (results_io.CV_RESULTS, results_io.MODEL_METRICS, results_io.TRAINING_STATUS):
        _add_notice(filename)

    print(f"Modelo simulado: {SIM_MODEL} (sub-tarea C) · semilla {SEED}")
    print(f"  folds simulados : {[f['fold'] for f in sim_folds]}")
    print(f"  F1-macro CV     : {summary['f1_macro']['mean']:.6g} "
          f"(± {summary['f1_macro']['std']:.3g}, IC95 [{summary['f1_macro']['ci_lower']:.3g}, "
          f"{summary['f1_macro']['ci_upper']:.3g}])")
    print(f"  Mejor por CV    : {best}")
    for row in rows:
        print(f"    #{row['rank']} {row['model']:<9} F1-macro={row['f1_macro']:.6g} "
              f"crítico={row['critical_f1']}")
    print("RECORDATORIO: las métricas de BardsAI son FICTICIAS y serán reemplazadas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
