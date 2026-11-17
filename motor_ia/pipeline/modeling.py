"""Construcción, entrenamiento y decodificación de modelos de token classification.

Decisiones de compatibilidad
----------------------------
- ``TrainingArguments`` cambió nombres entre versiones (``evaluation_strategy`` ->
  ``eval_strategy``). Aquí los kwargs se filtran contra la firma real de la clase instalada,
  de modo que el código funciona sin fijar una versión concreta.
- La evaluación NO se delega a ``compute_metrics`` para las métricas finales: tras entrenar
  se ejecuta ``trainer.predict`` y se decodifican los logits a spans de carácter usando los
  offsets del tokenizador. Esto permite comparar modelos neuronales e híbridos en el mismo
  espacio (tipos normalizados).
"""
from __future__ import annotations

import inspect
import logging
import random
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from pipeline.data import MAX_LENGTH_DEFAULT, bio_label_names
from pipeline.labels import normalize_ai4

logger = logging.getLogger(__name__)

SEED = 42


def set_seeds(seed: int = SEED) -> None:
    """Fija semillas en todas las librerías relevantes (reproducibilidad estricta)."""
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    try:
        import transformers

        transformers.set_seed(seed)
    except Exception:  # noqa: BLE001
        pass


def get_device() -> str:
    """Devuelve ``"cuda"``, ``"mps"`` o ``"cpu"`` según disponibilidad real."""
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


@dataclass
class TrainedModel:
    """Artefacto en memoria de un modelo entrenado/fine-tuneado."""

    trainer: object
    tokenizer: object
    id2label: dict
    label2id: dict
    output_dir: str
    max_length: int = MAX_LENGTH_DEFAULT
    metrics: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Construcción
# ---------------------------------------------------------------------------
def load_tokenizer(hf_id: str):
    """Carga el tokenizador con fallback explícito si el id principal falla."""
    from transformers import AutoTokenizer

    try:
        return AutoTokenizer.from_pretrained(hf_id), hf_id
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"No se pudo cargar el tokenizador '{hf_id}': {exc}") from exc


def build_model_and_tokenizer(spec, hf_id: str | None = None):
    """Construye tokenizador + modelo con cabecera de token classification ajustada."""
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    labels = bio_label_names()
    id2label = {i: name for i, name in enumerate(labels)}
    label2id = {name: i for i, name in enumerate(labels)}

    resolved = hf_id or spec.hf_id
    try:
        tokenizer = AutoTokenizer.from_pretrained(resolved, add_prefix_space=False)
        model = AutoModelForTokenClassification.from_pretrained(
            resolved,
            num_labels=len(labels),
            id2label=id2label,
            label2id=label2id,
            ignore_mismatched_sizes=True,
        )
        return model, tokenizer, resolved
    except Exception as exc:  # noqa: BLE001
        if not spec.fallback_hf_id or spec.fallback_hf_id == resolved:
            raise RuntimeError(f"No se pudo cargar '{resolved}': {exc}") from exc
        logger.warning("Fallo al cargar '%s' (%s). Se usa el fallback '%s'.", resolved, exc, spec.fallback_hf_id)
        tokenizer = AutoTokenizer.from_pretrained(spec.fallback_hf_id, add_prefix_space=False)
        model = AutoModelForTokenClassification.from_pretrained(
            spec.fallback_hf_id,
            num_labels=len(labels),
            id2label=id2label,
            label2id=label2id,
            ignore_mismatched_sizes=True,
        )
        return model, tokenizer, spec.fallback_hf_id


def _accepted_kwargs(cls, kwargs: dict) -> dict:
    """Filtra kwargs según la firma real de ``cls`` (compatibilidad entre versiones)."""
    signature = inspect.signature(cls.__init__)
    accepted = set(signature.parameters)
    filtered = {k: v for k, v in kwargs.items() if k in accepted}
    dropped = sorted(set(kwargs) - set(filtered))
    if dropped:
        logger.debug("TrainingArguments: kwargs ignorados por la versión instalada: %s", dropped)
    return filtered


def build_training_args(output_dir, hp: dict, has_eval: bool = True, seed: int = SEED,
                        persist: bool = False):
    """Construye ``TrainingArguments``.

    ``persist=False`` (por defecto) desactiva el guardado de checkpoints. Esto es
    imprescindible en las ejecuciones de Optuna/hiperparámetros: guardar ~600 MB por
    trial agotaba el disco. Solo el artefacto final (``persist=True``) se escribe.
    """
    from transformers import TrainingArguments

    device = get_device()
    kwargs = {
        "output_dir": str(output_dir),
        "learning_rate": float(hp.get("learning_rate", 2e-5)),
        "per_device_train_batch_size": int(hp.get("batch_size", 16)),
        "per_device_eval_batch_size": int(hp.get("batch_size", 16)),
        "num_train_epochs": float(hp.get("epochs", 5)),
        "warmup_ratio": float(hp.get("warmup_ratio", 0.1)),
        "weight_decay": float(hp.get("weight_decay", 0.01)),
        "logging_steps": 50,
        "seed": seed,
        "data_seed": seed,
        "report_to": [],
        "load_best_model_at_end": bool(persist and has_eval),
        "metric_for_best_model": "f1_macro",
        "greater_is_better": True,
        "evaluation_strategy": "epoch",
        "eval_strategy": "epoch",
        "save_strategy": "epoch" if persist else "no",
        "save_total_limit": 1 if persist else None,
        "fp16": device == "cuda",
        "dataloader_num_workers": 0,
    }
    return TrainingArguments(**_accepted_kwargs(TrainingArguments, kwargs))


def build_trainer(model, tokenizer, args, train_ds, eval_ds=None, callbacks=None):
    """Crea el ``Trainer`` con data collator y early stopping."""
    from transformers import DataCollatorForTokenClassification, Trainer

    id2label = model.config.id2label

    def compute_metrics(eval_pred):
        from pipeline.metrics import _seq_token_prf

        predictions = np.asarray(eval_pred.predictions)
        label_ids = np.asarray(eval_pred.label_ids)
        pred_ids = predictions.argmax(-1)
        true_seqs, pred_seqs = [], []
        for pred_row, label_row in zip(pred_ids, label_ids):
            true_seq, pred_seq = [], []
            for p, l in zip(pred_row, label_row):
                if int(l) == -100:
                    continue
                true_seq.append(id2label.get(int(l), "O"))
                pred_seq.append(id2label.get(int(p), "O"))
            true_seqs.append(true_seq)
            pred_seqs.append(pred_seq)
        result = _seq_token_prf(true_seqs, pred_seqs)
        return {"f1_macro": result["f1_macro"], "f1_micro": result["f1_micro"],
                "precision": result["precision_micro"], "recall": result["recall_micro"]}

    kwargs = {
        "model": model,
        "args": args,
        "train_dataset": train_ds,
        "eval_dataset": eval_ds,
        "data_collator": DataCollatorForTokenClassification(tokenizer),
        "compute_metrics": compute_metrics,
        "callbacks": callbacks or [],
    }
    # ``tokenizer`` se renombró a ``processing_class`` en transformers 5.x.
    if "processing_class" in inspect.signature(Trainer.__init__).parameters:
        kwargs["processing_class"] = tokenizer
    else:
        kwargs["tokenizer"] = tokenizer
    return Trainer(**kwargs)


def build_early_stopping(patience: int = 2):
    from transformers import EarlyStoppingCallback

    return EarlyStoppingCallback(early_stopping_patience=patience)


# ---------------------------------------------------------------------------
# Decodificación
# ---------------------------------------------------------------------------
def spans_from_bio(tags: list[str], offsets: list[tuple[int, int]]) -> list[tuple[int, int, str]]:
    """Convierte una secuencia BIO + offsets en spans ``(start, end, label_ai4)``."""
    spans: list[tuple[int, int, str]] = []
    current_label: str | None = None
    current_start: int | None = None
    current_end: int | None = None

    def _flush() -> None:
        nonlocal current_label, current_start, current_end
        if current_label is not None and current_start is not None:
            spans.append((current_start, current_end, current_label))
        current_label, current_start, current_end = None, None, None

    for tag, (o_start, o_end) in zip(tags, offsets):
        if o_start == o_end:  # token especial
            continue
        if tag == "O":
            _flush()
            continue
        prefix, _, label = tag.partition("-")
        if prefix == "B" or label != current_label:
            _flush()
            current_label, current_start, current_end = label, o_start, o_end
        else:
            current_end = o_end
    _flush()
    return spans


def decode_predictions(trainer, dataset, tokenizer, max_length: int, id2label: dict) -> list[dict]:
    """Decodifica logits a BIO + spans (gold y predichos) y probabilidad PII por token.

    Devuelve una lista alineada con ``dataset`` con:
    ``uid``, ``gold_bio``, ``pred_bio``, ``gold_spans``, ``pred_spans``, ``pii_prob``.
    """
    output = trainer.predict(dataset)
    logits = np.asarray(output.predictions)
    label_ids = np.asarray(output.label_ids)

    o_id = next((i for i, name in id2label.items() if name == "O"), 0)
    results: list[dict] = []

    for index in range(len(dataset)):
        row = dataset[index]
        text = row["source_text"]
        encoded = tokenizer(text, truncation=True, max_length=max_length, return_offsets_mapping=True)
        offsets = [tuple(off) for off in encoded["offset_mapping"]]

        row_logits = logits[index][: len(offsets)]
        pred_ids = row_logits.argmax(-1)
        # softmax estable
        shifted = row_logits - row_logits.max(-1, keepdims=True)
        exp = np.exp(shifted)
        probs = exp / exp.sum(-1, keepdims=True)

        pred_tags, gold_tags, pii_probs = [], [], []
        for pos, (o_start, o_end) in enumerate(offsets):
            if o_start == o_end:
                continue
            pred_tags.append(id2label.get(int(pred_ids[pos]), "O"))
            gold_id = int(label_ids[index][pos]) if pos < label_ids[index].shape[0] else -100
            gold_tags.append(id2label.get(gold_id, "O") if gold_id != -100 else "O")
            pii_probs.append(float(1.0 - probs[pos][o_id]))

        gold_spans = list(zip(row["span_starts"], row["span_ends"], row["span_labels"]))
        pred_raw = spans_from_bio(pred_tags, offsets)
        pred_spans = [(s, e, normalize_ai4(label).pii_type) for s, e, label in pred_raw]

        results.append(
            {
                "uid": row["uid"],
                "gold_bio": gold_tags,
                "pred_bio": pred_tags,
                "gold_spans": gold_spans,
                "pred_spans": pred_spans,
                "pii_prob": pii_probs,
            }
        )
    return results


def train_and_predict(spec, train_ds, eval_ds, hp: dict, output_dir, run_name: str,
                      max_length: int = MAX_LENGTH_DEFAULT, seed: int = SEED,
                      persist: bool = False) -> tuple[TrainedModel, list[dict]]:
    """Entrena sobre ``train_ds``, evalúa en ``eval_ds`` y devuelve predicciones decodificadas.

    ``persist=True`` escribe el modelo final en ``output_dir`` (solo para el artefacto
    definitivo). Las ejecuciones de Optuna/folds usan ``persist=False`` para no consumir disco.
    """
    set_seeds(seed)
    model, tokenizer, resolved_id = build_model_and_tokenizer(spec, hf_id=hp.get("hf_id"))
    args = build_training_args(output_dir, hp, has_eval=eval_ds is not None, seed=seed, persist=persist)
    trainer = build_trainer(
        model, tokenizer, args, train_ds, eval_ds,
        callbacks=[build_early_stopping(int(hp.get("early_stopping_patience", 2)))] if eval_ds is not None else [],
    )
    trainer.train(resume_from_checkpoint=True if _has_checkpoint(output_dir) else None)
    if persist and eval_ds is not None:
        trainer.save_model(str(output_dir))
        tokenizer.save_pretrained(str(output_dir))
        _purge_checkpoints(output_dir)

    predictions = decode_predictions(trainer, eval_ds, tokenizer, max_length, model.config.id2label) if eval_ds is not None else []
    trained = TrainedModel(
        trainer=trainer,
        tokenizer=tokenizer,
        id2label=dict(model.config.id2label),
        label2id=dict(model.config.label2id),
        output_dir=str(output_dir),
        max_length=max_length,
        metrics={},
    )
    return trained, predictions


def _has_checkpoint(output_dir) -> bool:
    """``True`` si hay un checkpoint **válido** (con ``trainer_state.json``) para reanudar.

    Un directorio ``checkpoint-*`` sin ``trainer_state.json`` es un residuo de una escritura
    interrumpida (p. ej. disco lleno) y NO debe usarse para reanudar.
    """
    candidate = Path(output_dir)
    if not candidate.exists():
        return False
    return any((ckpt / "trainer_state.json").exists() for ckpt in candidate.glob("checkpoint-*"))


def _purge_checkpoints(output_dir) -> None:
    """Elimina los ``checkpoint-*`` de Trainer tras guardar el artefacto final.

    Estos directorios contienen los estados del optimizador (~2-3× el peso del modelo) y no
    son necesarios una vez materializado el artefacto final: eliminarlos evita duplicar
    pesos en disco.
    """
    import shutil

    for ckpt in Path(output_dir).glob("checkpoint-*"):
        if ckpt.is_dir():
            shutil.rmtree(ckpt, ignore_errors=True)


# ---------------------------------------------------------------------------
# Inferencia sobre texto suelto (modelos híbridos y producción)
# ---------------------------------------------------------------------------
def predict_spans_for_text(model, tokenizer, id2label: dict, text: str,
                           max_length: int = MAX_LENGTH_DEFAULT, threshold: float = 0.0) -> list[tuple[int, int, str, float, str]]:
    """Predice spans ``(start, end, tipo_normalizado, score, "neural")`` sobre un texto.

    Se usa para alimentar la fusión híbrida y el endpoint /detect del backend. El ``score``
    es la probabilidad máxima (softmax) de los tokens que cubren el span.
    """
    import torch

    if not text or not text.strip():
        return []
    model.eval()
    device = next(model.parameters()).device
    encoded = tokenizer(text, truncation=True, max_length=max_length, return_offsets_mapping=True)
    offsets = [tuple(off) for off in encoded.pop("offset_mapping")]
    input_ids = torch.tensor([encoded["input_ids"]], device=device)
    attention_mask = torch.tensor([encoded["attention_mask"]], device=device)
    with torch.no_grad():
        logits = model(input_ids=input_ids, attention_mask=attention_mask).logits[0]
    probs = torch.softmax(logits, dim=-1).cpu().numpy()
    pred_ids = probs.argmax(-1)

    tags = [id2label.get(int(i), "O") for i in pred_ids]
    spans = spans_from_bio(tags, offsets)

    out: list[tuple[int, int, str, float, str]] = []
    for start, end, label in spans:
        score = 0.0
        for pos, (o_start, o_end) in enumerate(offsets):
            if o_end <= start or o_start >= end or o_start == o_end:
                continue
            score = max(score, float(probs[pos][pred_ids[pos]]))
        if score >= threshold:
            out.append((start, end, normalize_ai4(label).pii_type, round(score, 4), "neural"))
    return out


def make_neural_span_fn(model, tokenizer, id2label: dict, max_length: int = MAX_LENGTH_DEFAULT, threshold: float = 0.0):
    """Devuelve ``text -> list[hybrid.Span]`` para la fusión de los modelos híbridos."""
    from pipeline.hybrid import Span

    def _fn(text: str) -> list[Span]:
        return [
            Span(start, end, pii_type, score, source)
            for start, end, pii_type, score, source in predict_spans_for_text(
                model, tokenizer, id2label, text, max_length=max_length, threshold=threshold
            )
        ]

    return _fn


class InferencePredictor:
    """Adapta un modelo ya entrenado a la interfaz ``predict(dataset)`` de ``Trainer``.

    Permite reutilizar ``decode_predictions`` sobre modelos cargados desde disco (evaluación
    del test reservado y del conjunto externo) sin reconstruir un ``Trainer`` con estado.
    """

    def __init__(self, model, tokenizer, batch_size: int = 16):
        self.model = model
        self.tokenizer = tokenizer
        self.batch_size = batch_size

    def predict(self, dataset):
        from transformers import DataCollatorForTokenClassification, Trainer, TrainingArguments

        args = TrainingArguments(**_accepted_kwargs(TrainingArguments, {
            "output_dir": ".",
            "per_device_eval_batch_size": self.batch_size,
            "report_to": [],
        }))
        trainer = Trainer(
            model=self.model,
            args=args,
            data_collator=DataCollatorForTokenClassification(self.tokenizer),
        )
        return trainer.predict(dataset)
