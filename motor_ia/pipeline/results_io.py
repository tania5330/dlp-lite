"""Lectura/escritura de los archivos de resultados del motor de IA.

Todos los archivos viven en ``motor_ia/results/`` y se escriben de forma **atómica**
(fichero temporal + ``os.replace``) para que Streamlit nunca lea un JSON a medias.
La escritura ocurre INMEDIATAMENTE después de cada fold, no al final del entrenamiento.

Esquema de ``results/``
-----------------------
::

    eda_summary.json          # estadísticas descriptivas del dataset
    training_status.json      # estado por modelo: pending/running/completed/failed
    cv_results.json           # 5 folds externos por modelo + agregado
    model_metrics.json        # métricas finales por modelo (CV + test reservado)
    model_comparison.json     # tabla comparativa (la que pinta la pestaña)
    statistical_tests.json    # McNemar + intervalos bootstrap
    external_eval_results.json# evaluación en piimb/mapa-eur-lex-pii (es)
    model_registry.json       # registro de modelos (ruta, fecha, hiperparámetros)
    predictions/<modelo>/fold_<k>.json  # conteos por documento (para estadística real)
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pipeline import paths

_LOCK = threading.RLock()

EDA_SUMMARY = "eda_summary.json"
TRAINING_STATUS = "training_status.json"
CV_RESULTS = "cv_results.json"
MODEL_METRICS = "model_metrics.json"
MODEL_COMPARISON = "model_comparison.json"
STATISTICAL_TESTS = "statistical_tests.json"
EXTERNAL_EVAL = "external_eval_results.json"
MODEL_REGISTRY = "model_registry.json"

_ALL_FILES = (
    EDA_SUMMARY, TRAINING_STATUS, CV_RESULTS, MODEL_METRICS,
    MODEL_COMPARISON, STATISTICAL_TESTS, EXTERNAL_EVAL, MODEL_REGISTRY,
)


def now_iso() -> str:
    """Marca temporal UTC en ISO-8601 (segundos)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------- IO
def read_json(path: Path | str, default: Any = None) -> Any:
    """Lee un JSON. Devuelve ``default`` si no existe (no lanza excepción por ausencia)."""
    p = Path(path)
    if not p.exists():
        return default
    with _LOCK:
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return default


def write_json(path: Path | str, payload: Any) -> Path:
    """Escribe un JSON de forma atómica."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with _LOCK:
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, p)
    return p


def update_json(path: Path | str, mutator: Callable[[Any], Any], default: Any = None) -> Any:
    """Aplica ``mutator`` al contenido actual y persiste el resultado (atómico)."""
    with _LOCK:
        current = read_json(path, default)
        updated = mutator(current)
        write_json(path, updated)
        return updated


# --------------------------------------------------------------- inicialización
def _skeleton(model_names: list[str]) -> dict[str, Any]:
    return {
        "updated_at": now_iso(),
        "n_outer_folds": 5,
        "n_inner_folds": 3,
        "seed": 42,
        "models": {name: {"folds": [], "summary": None} for name in model_names},
    }


def initialize_results(model_names: list[str]) -> None:
    """Crea los esqueletos de todos los JSON si no existen (idempotente)."""
    paths.ensure_dirs()
    if read_json(paths.result_path(TRAINING_STATUS), None) is None:
        write_json(
            paths.result_path(TRAINING_STATUS),
            {
                "updated_at": now_iso(),
                "models": {
                    name: {
                        "status": "pending", "progress": 0.0, "folds_done": 0, "folds_total": 5,
                        "best_f1_macro": None, "started_at": None, "finished_at": None, "error": None,
                    }
                    for name in model_names
                },
            },
        )
    if read_json(paths.result_path(CV_RESULTS), None) is None:
        write_json(paths.result_path(CV_RESULTS), _skeleton(model_names))
    if read_json(paths.result_path(MODEL_METRICS), None) is None:
        write_json(
            paths.result_path(MODEL_METRICS),
            {
                "updated_at": now_iso(),
                "selection_criterion": "mayor F1-macro en validación cruzada anidada (ai4privacy es)",
                "tiebreak_criterion": "mayor F1 en entidades críticas (DNI/NIE, IBAN/cuenta, credenciales, tarjeta)",
                "models": {},
                "best_model": None,
                "ranking": [],
            },
        )
    if read_json(paths.result_path(STATISTICAL_TESTS), None) is None:
        write_json(
            paths.result_path(STATISTICAL_TESTS),
            {"updated_at": now_iso(), "mcnemar": [], "bootstrap": {}, "method": "doc-level paired tests"},
        )
    if read_json(paths.result_path(EXTERNAL_EVAL), None) is None:
        write_json(
            paths.result_path(EXTERNAL_EVAL),
            {
                "updated_at": now_iso(),
                "dataset": "piimb/mapa-eur-lex-pii",
                "language": "es",
                "disclaimer": (
                    "mapa-eur-lex-pii es texto legal real con proyección por LLM. Solo se usa como "
                    "conjunto de test externo (nunca para entrenamiento ni hiperparámetros). No incluye "
                    "DNI, NIE, IBAN español, contraseñas ni claves API, por lo que esos tipos no son evaluables."
                ),
                "models": {},
            },
        )
    if read_json(paths.result_path(MODEL_REGISTRY), None) is None:
        write_json(paths.result_path(MODEL_REGISTRY), {"updated_at": now_iso(), "models": {}, "best_model": None})
    if read_json(paths.result_path(MODEL_COMPARISON), None) is None:
        write_json(paths.result_path(MODEL_COMPARISON), {"updated_at": now_iso(), "rows": []})
    if read_json(paths.result_path(EDA_SUMMARY), None) is None:
        write_json(paths.result_path(EDA_SUMMARY), None)


# ------------------------------------------------------------------- mutadores
def set_model_status(model: str, **fields: Any) -> dict:
    """Actualiza el bloque de estado de un modelo en ``training_status.json``."""

    def _mutate(data: Any) -> dict:
        data = data or {"models": {}}
        data.setdefault("models", {}).setdefault(model, {})
        data["models"][model].update(fields)
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(TRAINING_STATUS), _mutate)


def get_model_status(model: str) -> dict:
    data = read_json(paths.result_path(TRAINING_STATUS), {}) or {}
    return (data.get("models") or {}).get(model, {})


def upsert_cv_fold(model: str, fold_record: dict) -> dict:
    """Añade/reemplaza el resultado de un fold externo y sobrescribe en disco YA."""

    def _mutate(data: Any) -> dict:
        data = data or _skeleton([])
        data.setdefault("n_outer_folds", 5)
        data.setdefault("n_inner_folds", 3)
        data.setdefault("models", {})
        block = data["models"].setdefault(model, {"folds": [], "summary": None})
        folds = [f for f in block.get("folds", []) if f.get("fold") != fold_record.get("fold")]
        folds.append(fold_record)
        block["folds"] = sorted(folds, key=lambda f: f.get("fold", 0))
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(CV_RESULTS), _mutate)


def set_cv_summary(model: str, summary: dict) -> dict:
    def _mutate(data: Any) -> dict:
        data = data or _skeleton([])
        data.setdefault("models", {}).setdefault(model, {"folds": [], "summary": None})
        data["models"][model]["summary"] = summary
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(CV_RESULTS), _mutate)


def set_model_metrics(model: str, entry: dict) -> dict:
    def _mutate(data: Any) -> dict:
        data = data or {"models": {}}
        data.setdefault("models", {})[model] = entry
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(MODEL_METRICS), _mutate)


def set_external_eval(model: str, entry: dict) -> dict:
    def _mutate(data: Any) -> dict:
        data = data or {"models": {}}
        data.setdefault("models", {})[model] = entry
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(EXTERNAL_EVAL), _mutate)


def set_statistical_tests(payload: dict) -> dict:
    def _mutate(data: Any) -> dict:
        data = data or {}
        # Elimina marcas de simulación heredadas de ejecuciones anteriores: los
        # datos escritos aquí proceden de la evaluación real.
        data.pop("simulated", None)
        data.pop("simulation_notice", None)
        data.update(payload)
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(STATISTICAL_TESTS), _mutate)


def set_comparison_rows(rows: list[dict], best_model: str | None = None) -> dict:
    payload = {"updated_at": now_iso(), "rows": rows, "best_model": best_model}
    return write_json(paths.result_path(MODEL_COMPARISON), payload)


def set_registry(model: str, entry: dict, best_model: str | None = None) -> dict:
    def _mutate(data: Any) -> dict:
        data = data or {"models": {}}
        data.setdefault("models", {})[model] = entry
        if best_model is not None:
            data["best_model"] = best_model
        data["updated_at"] = now_iso()
        return data

    return update_json(paths.result_path(MODEL_REGISTRY), _mutate)


# ------------------------------------------------------------- predicciones crudas
def save_fold_predictions(model: str, fold: int, records: list[dict]) -> Path:
    """Persiste los conteos por documento de un fold (base de McNemar/bootstrap)."""
    path = paths.PREDICTIONS_DIR / model / f"fold_{fold}.json"
    return write_json(path, {"model": model, "fold": fold, "records": records, "written_at": now_iso()})


def load_fold_predictions(model: str) -> list[dict]:
    """Carga y concatena los registros por documento de todos los folds de un modelo."""
    folder = paths.PREDICTIONS_DIR / model
    records: list[dict] = []
    if not folder.exists():
        return records
    for path in sorted(folder.glob("fold_*.json")):
        data = read_json(path, {}) or {}
        records.extend(data.get("records", []))
    return records


def has_any_results() -> bool:
    """``True`` si existe algún archivo de resultados con contenido real."""
    for name in (CV_RESULTS, MODEL_METRICS, EDA_SUMMARY, EXTERNAL_EVAL):
        data = read_json(paths.result_path(name), None)
        if not data:
            continue
        if name == EDA_SUMMARY:
            return True
        if isinstance(data, dict) and (data.get("models") or data.get("rows")):
            return True
    return False
