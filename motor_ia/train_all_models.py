"""Entrena **un** modelo (una sub-tarea A-E) con validación cruzada anidada real.

El enunciado exige ejecutar las 5 sub-tareas por separado, no todas de golpe. Este script
implementa exactamente eso: cada invocación entrena un único modelo, persiste sus
resultados fold a fold y devuelve el resumen.

Ejemplos::

    python train_all_models.py --list
    python train_all_models.py --model A                 # OpenMed
    python train_all_models.py --model OpenMed --trials 20
    python train_all_models.py --model Hibrido-2 --max-rows 6000 --epochs-cap 3

Banderas útiles para ejecuciones de viabilidad (CPU, sin GPU):
    --max-rows      submuestrea el pool de CV (estratificado, determinista)
    --epochs-cap    limita las épocas máximas de Optuna
    --trials        nº de trials de Optuna por fold externo (mínimo recomendado: 10-20)
    --outer/--inner nº de folds (por defecto 5/3, como exige el enunciado)

Persistencia (obligatoria):
- ``results/cv_results.json``: un registro por fold externo, escrito INMEDIATAMENTE.
- ``results/predictions/<modelo>/fold_<k>.json``: conteos por documento (McNemar/bootstrap).
- ``optuna_studies/<modelo>.db``: estudio Optuna persistido (reanudable).
- ``checkpoints/<modelo>/``: checkpoints de HuggingFace (reanudables).
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import nested_cv, results_io  # noqa: E402
from pipeline.model_specs import MODEL_ORDER, MODEL_SPECS, SUBTASK_ORDER  # noqa: E402

logger = logging.getLogger("train_all_models")


def resolve_model(token: str) -> str:
    """Acepta nombre (``OpenMed``) o letra de sub-tarea (``A``)."""
    if token in MODEL_SPECS:
        return token
    upper = token.upper()
    if upper in SUBTASK_ORDER:
        for spec in MODEL_SPECS.values():
            if spec.subtask == upper:
                return spec.name
    raise SystemExit(f"Modelo desconocido: {token!r}. Opciones: {list(MODEL_ORDER)} o {list(SUBTASK_ORDER)}.")


def notify_n8n(model_name: str, summary: dict) -> dict:
    """Notifica a n8n el fin del entrenamiento. Nunca interrumpe el pipeline."""
    try:
        from integrations.n8n_client import N8NClient

        return N8NClient().notify_training_completed_sync(model_name, summary)
    except Exception as exc:  # noqa: BLE001 - integración opcional
        logger.warning("No se pudo notificar a n8n: %s", exc)
        return {"ok": False, "error": str(exc)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="Nombre del modelo o letra de sub-tarea (A-E).")
    parser.add_argument("--list", action="store_true", help="Lista los modelos y sale.")
    parser.add_argument("--trials", type=int, default=nested_cv.N_TRIALS_DEFAULT,
                        help="Trials de Optuna por fold externo (por defecto 20).")
    parser.add_argument("--outer", type=int, default=nested_cv.N_OUTER_FOLDS, help="Folds externos (5).")
    parser.add_argument("--inner", type=int, default=nested_cv.N_INNER_FOLDS, help="Folds internos (3).")
    parser.add_argument("--max-rows", type=int, default=None, help="Submuestreo del pool (viabilidad).")
    parser.add_argument("--epochs-cap", type=int, default=None, help="Máximo de épocas por trial.")
    parser.add_argument("--seed", type=int, default=nested_cv.SEED, help="Semilla (42).")
    parser.add_argument("--hf-id", default=None, help="Sobrescribe el id de HuggingFace del modelo.")
    parser.add_argument("--persist", dest="persist", action="store_true", default=True,
                        help="Materializa el artefacto FINAL del modelo (refit sobre el pool). "
                             "Nunca se guardan checkpoints por trial de Optuna. Activado por defecto.")
    parser.add_argument("--no-persist", dest="persist", action="store_false",
                        help="No materializar el artefacto final (solo se escriben las métricas JSON).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.list:
        print("Sub-tarea  Modelo      Tipo                 HF id")
        for name in MODEL_ORDER:
            spec = MODEL_SPECS[name]
            print(f"    {spec.subtask}      {name:<11} {spec.kind:<20} {spec.hf_id}")
        return 0

    if not args.model:
        raise SystemExit("Indica --model (o usa --list).")

    model_name = resolve_model(args.model)
    spec = MODEL_SPECS[model_name]
    print(f"Entrenando sub-tarea {spec.subtask}: {model_name} ({spec.kind}) · HF={args.hf_id or spec.hf_id}")

    try:
        summary = nested_cv.run_nested_cv(
            model_name=model_name,
            n_outer=args.outer,
            n_inner=args.inner,
            n_trials=args.trials,
            seed=args.seed,
            max_rows=args.max_rows,
            epochs_cap=args.epochs_cap,
            hf_id=args.hf_id,
            persist=args.persist,
        )
    except Exception as exc:  # noqa: BLE001 - se registra el error real y se propaga
        logger.exception("Fallo el entrenamiento de %s", model_name)
        results_io.set_model_status(model_name, status="failed", error=f"{type(exc).__name__}: {exc}",
                                    finished_at=results_io.now_iso())
        raise

    notification = notify_n8n(model_name, summary)
    print("-" * 78)
    print(f"{model_name}: F1-macro CV = {summary['f1_macro']['mean']:.4f} "
          f"± {summary['f1_macro']['std']:.4f} (IC95 {summary['f1_macro']['ci_lower']:.4f}–"
          f"{summary['f1_macro']['ci_upper']:.4f})")
    print(f"n8n notificado: {notification.get('ok')}")
    print(json.dumps({"cv_results": "motor_ia/results/cv_results.json"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
