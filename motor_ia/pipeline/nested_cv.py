"""Validación cruzada **anidada real** (5 folds externos × 3 internos) con Optuna.

Estructura obligatoria por fold externo
---------------------------------------
1. Búsqueda de hiperparámetros con **Optuna** sobre los 3 inner folds (mínimo 20 trials).
   Ningún inner fold toca ``outer_val`` → el fold externo queda *ciego*.
2. Reentrenamiento con los mejores hiperparámetros sobre ``outer_train``.
3. Evaluación **una sola vez** sobre ``outer_val``.
4. Persistencia inmediata del resultado del fold en ``results/cv_results.json`` y de los
   conteos por documento en ``results/predictions/<modelo>/fold_<k>.json``.

Garantías de reproducibilidad
-----------------------------
- Semilla fija (42) en particiones, inicialización de pesos y barajado.
- Optuna persiste en ``optuna_studies/<modelo>.db`` (SQLite): al reejecutar, continúa desde
  el último trial y **omite los folds ya completados** (idempotente).
- Los checkpoints de HuggingFace viven en ``checkpoints/<modelo>/`` y permiten reanudar.

No se inventa ninguna métrica: todo procede del entrenamiento/evaluación real.
"""
from __future__ import annotations

import logging
import time
from collections import Counter

import numpy as np

from pipeline import data as data_mod
from pipeline import modeling, paths, results_io
from pipeline.hybrid import hybrid_predict
from pipeline.labels import CRITICAL_AI4_LABELS, normalize_ai4
from pipeline.metrics import (
    bootstrap_f1,
    ci95,
    critical_f1,
    evaluate_span_documents,
    seqeval_token_metrics,
)
from pipeline.model_specs import MODEL_ORDER, get_spec

logger = logging.getLogger(__name__)

N_OUTER_FOLDS = 5
N_INNER_FOLDS = 3
N_TRIALS_DEFAULT = 20
SEED = 42
MAX_LENGTH = data_mod.MAX_LENGTH_DEFAULT

# Tipos normalizados considerados críticos (para el criterio de desempate).
CRITICAL_NORMAL_TYPES: tuple[str, ...] = tuple(
    sorted({normalize_ai4(label).pii_type for label in CRITICAL_AI4_LABELS})
)


# ---------------------------------------------------------------------------
# Datos y particiones
# ---------------------------------------------------------------------------
def load_pool_records(max_rows: int | None = None, seed: int = SEED) -> list[dict]:
    """Carga el pool de CV (train + validation = 85 %) conservando la clave de estrato."""
    pool = data_mod.load_cv_pool()
    records = [
        {
            "uid": str(row["uid"]),
            "source_text": row["source_text"],
            "span_starts": list(row["span_starts"]),
            "span_ends": list(row["span_ends"]),
            "span_labels": list(row["span_labels"]),
            "strat_key": row.get("strat_key", "__none__"),
        }
        for row in pool
    ]
    if max_rows and max_rows < len(records):
        records = _stratified_subsample(records, max_rows, seed)
    return records


def _stratified_subsample(records: list[dict], max_rows: int, seed: int) -> list[dict]:
    """Submuestreo estratificado determinista (para ejecuciones de viabilidad)."""
    rng = np.random.default_rng(seed)
    by_key: dict[str, list[int]] = {}
    for idx, rec in enumerate(records):
        by_key.setdefault(rec["strat_key"], []).append(idx)
    total = len(records)
    selected: list[int] = []
    for key, idxs in by_key.items():
        take = max(1, int(round(len(idxs) * max_rows / total)))
        take = min(take, len(idxs))
        chosen = rng.choice(idxs, size=take, replace=False)
        selected.extend(int(i) for i in chosen)
    return [records[i] for i in sorted(selected)]


def _safe_keys(records: list[dict], min_count: int) -> list[str]:
    """Reasigna a ``__rare__`` los estratos con menos de ``min_count`` miembros."""
    counts = Counter(rec["strat_key"] for rec in records)
    return [rec["strat_key"] if counts[rec["strat_key"]] >= min_count else "__rare__" for rec in records]


def make_splits(records: list[dict], n_splits: int, seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Particiones estratificadas deterministas ``(train_idx, val_idx)``."""
    from sklearn.model_selection import StratifiedKFold

    keys = _safe_keys(records, min_count=n_splits)
    splitter = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return [(tr, va) for tr, va in splitter.split(np.zeros(len(keys)), keys)]


# ---------------------------------------------------------------------------
# Espacio de búsqueda Optuna y utilidades
# ---------------------------------------------------------------------------
def suggest_hp(trial) -> dict:
    """Espacio de búsqueda exigido por el enunciado."""
    return {
        "learning_rate": trial.suggest_float("learning_rate", 1e-5, 5e-5, log=True),
        "batch_size": trial.suggest_categorical("batch_size", [8, 16, 32]),
        "epochs": trial.suggest_int("epochs", 3, 10),
        "warmup_ratio": trial.suggest_float("warmup_ratio", 0.0, 0.2),
        "weight_decay": trial.suggest_float("weight_decay", 0.0, 0.1),
    }


def create_study(model_name: str):
    """Crea/carga el estudio Optuna persistido en SQLite (continúa desde el último trial)."""
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    paths.OPTUNA_DIR.mkdir(parents=True, exist_ok=True)
    storage = f"sqlite:///{paths.OPTUNA_DIR / (model_name + '.db')}"
    try:
        return optuna.create_study(
            study_name=model_name, storage=storage, load_if_exists=True, direction="maximize"
        )
    except Exception as exc:  # noqa: BLE001 - sin persistencia seguimos en memoria
        logger.warning("Optuna sin persistencia para %s (%s). Estudio en memoria.", model_name, exc)
        return optuna.create_study(study_name=model_name, direction="maximize")


def best_params(model_name: str) -> dict | None:
    """Mejores hiperparámetros registrados para un modelo (o ``None`` si no hay estudio)."""
    try:
        import optuna
    except Exception:  # noqa: BLE001
        return None
    storage = f"sqlite:///{paths.OPTUNA_DIR / (model_name + '.db')}"
    try:
        study = optuna.load_study(study_name=model_name, storage=storage)
    except Exception:  # noqa: BLE001
        return None
    if not study.trials:
        return None
    params = dict(study.best_params)
    return params


# ---------------------------------------------------------------------------
# Entrenamiento + evaluación de una sola partición
# ---------------------------------------------------------------------------
def _hybrid_components(spec) -> tuple[str, ...]:
    return tuple("neural" if c in MODEL_ORDER else c for c in spec.components)


def train_eval_once(
    spec,
    train_records: list[dict],
    val_records: list[dict],
    hp: dict,
    output_dir,
    run_name: str,
    max_length: int = MAX_LENGTH,
    seed: int = SEED,
    persist: bool = False,
) -> dict:
    """Entrena en ``train_records`` y evalúa UNA vez en ``val_records``.

    Devuelve un diccionario con métricas agregadas, métricas token-level (si aplica) y los
    conteos por documento (base de McNemar/bootstrap).
    """
    hf_id = hp.get("hf_id")
    model, tokenizer, resolved_id = modeling.build_model_and_tokenizer(spec, hf_id=hf_id)

    train_ds = data_mod.tokenize_records(train_records, tokenizer, max_length=max_length)
    val_ds = data_mod.tokenize_records(val_records, tokenizer, max_length=max_length)

    trained, raw_predictions = modeling.train_and_predict(
        spec, train_ds, val_ds, hp, output_dir, run_name, max_length=max_length, seed=seed,
        persist=persist,
    )

    evaluated = evaluate_with_model(
        spec, trained.trainer.model, tokenizer, trained.id2label, val_records,
        raw_predictions=raw_predictions, max_length=max_length,
    )
    evaluated["resolved_hf_id"] = resolved_id
    evaluated["model_dir"] = str(output_dir)
    return evaluated


def evaluate_with_model(
    spec,
    model,
    tokenizer,
    id2label: dict,
    records: list[dict],
    raw_predictions: list[dict] | None = None,
    max_length: int = MAX_LENGTH,
    normalizer=None,
) -> dict:
    """Evalúa un modelo ya entrenado (neuronal o híbrido) sobre registros y devuelve métricas.

    ``raw_predictions`` sólo aplica a modelos neuronales y evita recomputar la inferencia.
    ``normalizer`` traduce las etiquetas doradas a la taxonomía normalizada (por defecto
    ai4privacy; para mapa-eur-lex-pii se pasa ``normalize_mapa``).
    """
    normalizer = normalizer or normalize_ai4
    if spec.is_hybrid:
        neural_fn = modeling.make_neural_span_fn(model, tokenizer, id2label, max_length=max_length)
        components = _hybrid_components(spec)
        documents = []
        for record in records:
            fused = hybrid_predict(record["source_text"], neural_fn=neural_fn, components=components)
            pred_spans = [(int(s), int(e), t) for s, e, t, _score, _src in fused["spans"]]
            documents.append(
                {
                    "uid": str(record["uid"]),
                    "gold_spans": list(zip(record["span_starts"], record["span_ends"], record["span_labels"])),
                    "pred_spans": pred_spans,
                }
            )
        doc_records, aggregate = evaluate_span_documents(documents, normalizer=normalizer)
        token_metrics = None
        hybrid_docs = documents
    else:
        if raw_predictions is None:
            inferred = data_mod.tokenize_records(records, tokenizer, max_length=max_length)
            raw_predictions = modeling.decode_predictions(
                modeling.InferencePredictor(model, tokenizer), inferred, tokenizer, max_length, id2label
            )
        documents = [
            {"uid": str(p["uid"]), "gold_spans": p["gold_spans"], "pred_spans": p["pred_spans"]}
            for p in raw_predictions
        ]
        doc_records, aggregate = evaluate_span_documents(documents, normalizer=normalizer)
        token_metrics = seqeval_token_metrics(
            [p["gold_bio"] for p in raw_predictions],
            [p["pred_bio"] for p in raw_predictions],
        )
        hybrid_docs = None

    metrics = {
        "f1_macro": aggregate["f1_macro"],
        "f1_micro": aggregate["f1_micro"],
        "precision_micro": aggregate["precision_micro"],
        "recall_micro": aggregate["recall_micro"],
        "critical_f1": critical_f1(doc_records, CRITICAL_NORMAL_TYPES),
        "n_documents": aggregate["n_documents"],
        "per_type": aggregate["per_type"],
    }
    if token_metrics is not None:
        metrics["token_f1_macro"] = token_metrics.get("f1_macro")
        metrics["token_f1_micro"] = token_metrics.get("f1_micro")
        metrics["token_backend"] = token_metrics.get("backend")

    return {
        "metrics": metrics,
        "doc_records": doc_records,
        "documents": documents,
        "hybrid_component_docs": hybrid_docs,
    }


# ---------------------------------------------------------------------------
# Media de los inner folds (objetivo de Optuna)
# ---------------------------------------------------------------------------
def _inner_objective_value(spec, outer_train_records, inner_splits, hp, fold, trial_number, max_length, seed) -> float:
    scores: list[float] = []
    for inner_index, (tr_idx, va_idx) in enumerate(inner_splits):
        tr_records = [outer_train_records[i] for i in tr_idx]
        va_records = [outer_train_records[i] for i in va_idx]
        out_dir = paths.CHECKPOINTS_DIR / spec.name / f"fold{fold}_inner{inner_index}_trial{trial_number}"
        result = train_eval_once(
            spec,
            tr_records,
            va_records,
            hp,
            out_dir,
            run_name=f"{spec.name}-f{fold}-i{inner_index}-t{trial_number}",
            max_length=max_length,
            seed=seed,
        )
        scores.append(result["metrics"]["f1_macro"])
    return float(np.mean(scores)) if scores else 0.0


# ---------------------------------------------------------------------------
# Bucle principal
# ---------------------------------------------------------------------------
def run_nested_cv(
    model_name: str,
    n_outer: int = N_OUTER_FOLDS,
    n_inner: int = N_INNER_FOLDS,
    n_trials: int = N_TRIALS_DEFAULT,
    seed: int = SEED,
    max_length: int = MAX_LENGTH,
    max_rows: int | None = None,
    epochs_cap: int | None = None,
    hf_id: str | None = None,
    persist: bool = True,
) -> dict:
    """Ejecuta la CV anidada completa de un modelo y persiste todo en disco.

    ``persist=True`` (por defecto) materializa **solo** el artefacto FINAL del modelo
    (``checkpoints/<modelo>/full``, reentrenado sobre todo el pool). Los trials de Optuna y
    los folds externos NUNCA escriben checkpoints (``save_strategy="no"``), para no agotar el
    disco. Con ``persist=False`` solo se escriben las métricas JSON.
    """
    spec = get_spec(model_name)
    paths.ensure_dirs()
    results_io.initialize_results(list(MODEL_ORDER))

    records = load_pool_records(max_rows=max_rows, seed=seed)
    outer_splits = make_splits(records, n_outer, seed)
    study = create_study(model_name)

    existing = results_io.read_json(paths.result_path(results_io.CV_RESULTS), {}) or {}
    done_folds = {f.get("fold") for f in (existing.get("models", {}).get(model_name, {}) or {}).get("folds", [])}

    results_io.set_model_status(
        model_name,
        status="running",
        started_at=results_io.now_iso(),
        folds_total=n_outer,
        error=None,
        n_pool_documents=len(records),
    )

    fold_metrics: list[dict] = []
    for fold, (tr_idx, va_idx) in enumerate(outer_splits):
        if fold in done_folds:
            logger.info("[%s] fold %d ya completado: se omite.", model_name, fold)
            stored = existing["models"][model_name]["folds"]
            fold_metrics.append(next(f for f in stored if f.get("fold") == fold))
            continue

        outer_train = [records[i] for i in tr_idx]
        outer_val = [records[i] for i in va_idx]
        inner_splits = make_splits(outer_train, n_inner, seed)

        logger.info("[%s] fold %d/%d · outer_train=%d outer_val=%d", model_name, fold + 1, n_outer, len(outer_train), len(outer_val))

        def objective(trial, _fold=fold, _inner=inner_splits, _train=outer_train):
            hp = suggest_hp(trial)
            if epochs_cap:
                hp["epochs"] = min(hp["epochs"], epochs_cap)
            if hf_id:
                hp["hf_id"] = hf_id
            trial.set_user_attr("fold", _fold)
            return _inner_objective_value(
                spec, _train, _inner, hp, _fold, trial.number, max_length, seed
            )

        trials_before = len(study.trials)
        study.optimize(objective, n_trials=n_trials, gc_after_trial=True)
        new_trials = study.trials[trials_before:]
        best_trial = max(new_trials, key=lambda t: (t.value if t.value is not None else float("-inf"))) if new_trials else study.best_trial

        hp = dict(best_trial.params)
        if epochs_cap:
            hp["epochs"] = min(hp["epochs"], epochs_cap)
        if hf_id:
            hp["hf_id"] = hf_id

        started = time.time()
        out_dir = paths.CHECKPOINTS_DIR / model_name / f"fold_{fold}"
        result = train_eval_once(
            spec, outer_train, outer_val, hp, out_dir,
            run_name=f"{model_name}-fold{fold}", max_length=max_length, seed=seed,
        )
        elapsed = time.time() - started
        m = result["metrics"]

        fold_record = {
            "fold": fold,
            "n_train": len(outer_train),
            "n_val": len(outer_val),
            "n_trials": len(new_trials),
            "inner_f1_macro_mean": best_trial.value,
            "f1_macro": m["f1_macro"],
            "f1_micro": m["f1_micro"],
            "precision_micro": m["precision_micro"],
            "recall_micro": m["recall_micro"],
            "critical_f1": m["critical_f1"],
            "token_f1_macro": m.get("token_f1_macro"),
            "per_type": m["per_type"],
            "best_params": hp,
            "resolved_hf_id": result["resolved_hf_id"],
            "seconds": round(elapsed, 1),
            "completed_at": results_io.now_iso(),
        }
        results_io.upsert_cv_fold(model_name, fold_record)
        results_io.save_fold_predictions(model_name, fold, result["doc_records"])
        results_io.set_model_status(
            model_name,
            status="running",
            progress=round((fold + 1) / n_outer, 3),
            folds_done=fold + 1,
            best_f1_macro=max(f.get("f1_macro", 0.0) for f in [*fold_metrics, fold_record]),
        )
        fold_metrics.append(fold_record)

    f1_values = [f["f1_macro"] for f in fold_metrics if f.get("f1_macro") is not None]
    crit_values = [f.get("critical_f1") for f in fold_metrics if f.get("critical_f1") is not None]
    summary = {
        "n_outer_folds": n_outer,
        "n_inner_folds": n_inner,
        "f1_macro": ci95(f1_values),
        "critical_f1": ci95(crit_values),
        "completed_at": results_io.now_iso(),
    }
    results_io.set_cv_summary(model_name, summary)
    results_io.set_model_status(
        model_name,
        status="completed",
        progress=1.0,
        folds_done=len(fold_metrics),
        best_f1_macro=summary["f1_macro"]["mean"],
        finished_at=results_io.now_iso(),
    )
    logger.info("[%s] CV completada · F1-macro = %.4f ± %.4f", model_name,
                summary["f1_macro"]["mean"] or 0.0, summary["f1_macro"]["std"] or 0.0)
    if persist:
        logger.info("[%s] persist=True · materializando artefacto final en checkpoints/%s/full …",
                    model_name, model_name)
        refit_on_pool(model_name, seed=seed, max_rows=max_rows, epochs_cap=epochs_cap)
    return summary


def bootstrap_for_model(model_name: str, n_resamples: int = 1000, seed: int = SEED) -> dict:
    """Bootstrap real del F1 sobre los documentos predichos en todos los folds."""
    records = results_io.load_fold_predictions(model_name)
    return bootstrap_f1(records, n_resamples=n_resamples, seed=seed)


def per_fold_predictions(model_name: str) -> list[dict]:
    return results_io.load_fold_predictions(model_name)


def refit_on_pool(
    model_name: str,
    hp: dict | None = None,
    seed: int = SEED,
    max_length: int = MAX_LENGTH,
    max_rows: int | None = None,
    epochs_cap: int | None = None,
    holdout_ratio: float = 0.05,
    reuse_existing: bool = False,
) -> dict:
    """Reentrena el modelo en **todo** el pool de CV (85 %) con los mejores hiperparámetros.

    Se reserva una fracción mínima (5 % por defecto) únicamente para la selección del mejor
    checkpoint por época (early stopping). Esa fracción se excluye del entrenamiento, por lo
    que NO hay fuga de datos. Artefacto final en ``checkpoints/<modelo>/full``.

    ``reuse_existing=True`` devuelve el artefacto ya presente en disco sin volver a entrenar
    (idempotencia: evita reentrenar dos veces el mismo modelo si ya se ejecutó).
    """
    spec = get_spec(model_name)
    out_dir = paths.CHECKPOINTS_DIR / model_name / "full"
    if reuse_existing and (out_dir / "config.json").exists():
        logger.info("[%s] reutilizando artefacto existente en %s", model_name, paths.rel(out_dir))
        return {"model_dir": str(out_dir), "metrics": {}, "hyperparameters": {}, "reused": True}

    records = load_pool_records(max_rows=max_rows, seed=seed)
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(records))
    n_holdout = max(1, int(len(records) * holdout_ratio))
    val_idx = set(int(i) for i in order[:n_holdout])
    train_records = [rec for i, rec in enumerate(records) if i not in val_idx]
    val_records = [records[int(i)] for i in order[:n_holdout]]

    params = dict(hp or best_params(model_name) or {})
    params.setdefault("learning_rate", 2e-5)
    params.setdefault("batch_size", 16)
    params.setdefault("epochs", 5)
    params.setdefault("warmup_ratio", 0.1)
    params.setdefault("weight_decay", 0.01)
    if epochs_cap:
        params["epochs"] = min(int(params["epochs"]), epochs_cap)

    out_dir = paths.CHECKPOINTS_DIR / model_name / "full"
    result = train_eval_once(
        spec, train_records, val_records, params, out_dir,
        run_name=f"{model_name}-full", max_length=max_length, seed=seed, persist=True,
    )
    return {"model_dir": str(out_dir), "metrics": result["metrics"], "hyperparameters": params}

