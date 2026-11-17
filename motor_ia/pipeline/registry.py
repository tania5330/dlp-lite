"""Selección del mejor modelo, promoción a producción y exportación para LangFlow.

Reglas de selección (las fija el enunciado)
-------------------------------------------
- **Criterio principal**: mayor F1-macro medio en la validación cruzada anidada sobre
  ai4privacy (única métrica con cobertura completa de tipos de PII).
- **Desempate**: mayor F1 medio en entidades **críticas** (DNI/NIE, IBAN/cuenta,
  credenciales, tarjeta) en la misma CV.
- El rendimiento en ``piimb/mapa-eur-lex-pii`` se usa **solo como referencia**, nunca como
  criterio de selección (cubre un subconjunto reducido de tipos).

Artefactos generados
--------------------
- ``production_model/``  **única** copia física del modelo ganador; la consume ``POST /detect``
  y la pestaña de inferencia. Los pesos se **mueven** aquí desde ``checkpoints/<modelo>/full``.
- ``best_model/``        enlace (junction en Windows, symlink en POSIX) a ``production_model/``;
  NUNCA duplica pesos. Si el sistema no permite enlaces, se omite.
- ``langflow_export/``   notas de importación para LangFlow (sin copia de pesos; el modelo
  vive en ``production_model/``).
- ``results/model_registry.json``  registro con métricas, ruta, fecha e hiperparámetros.
"""
from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

from pipeline import paths, results_io
from pipeline.model_specs import MODEL_ORDER

logger = logging.getLogger(__name__)

# Archivos de Trainer que NO deben copiarse (peso muerto: optimizador, estados de RNG…).
_IGNORE = shutil.ignore_patterns(
    "checkpoint-*", "optimizer.pt", "scheduler.pt", "rng_state.pth",
    "trainer_state.json", "training_args.bin", "*.tmp",
)


# ---------------------------------------------------------------------------
# Carga de modelos desde disco
# ---------------------------------------------------------------------------
def load_model_for_inference(model_dir: str | Path):
    """Carga tokenizador + modelo HF desde ``model_dir``. Error explícito si no existe."""
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    directory = Path(model_dir)
    if not directory.exists():
        raise FileNotFoundError(f"No existe el directorio de modelo: {directory}")
    tokenizer = AutoTokenizer.from_pretrained(str(directory))
    model = AutoModelForTokenClassification.from_pretrained(str(directory))
    return model, tokenizer, dict(model.config.id2label)


def move_model_artifacts(src: str | Path, dst: str | Path) -> Path:
    """**Mueve** los artefactos del modelo (sin checkpoints ni estados del optimizador).

    Deja una **única copia física** en ``dst``: copia los archivos necesarios y elimina el
    origen. Nunca se duplican los pesos del modelo en disco.
    """
    source, target = Path(src), Path(dst)
    if not source.exists():
        raise FileNotFoundError(f"Origen inexistente: {source}")
    if source.resolve() == target.resolve():
        return target
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=_IGNORE)
    shutil.rmtree(source)
    return target


def _link_or_skip(link_dir: Path, target_dir: Path) -> Path | None:
    """Crea ``link_dir`` como enlace (junction en Windows, symlink en POSIX) a ``target_dir``.

    No duplica pesos. Si el sistema no permite enlaces, se omite ``link_dir``; el modelo
    sigue disponible en ``target_dir``.
    """
    link_dir, target_dir = Path(link_dir), Path(target_dir)
    if link_dir.exists() or link_dir.is_symlink():
        try:
            if link_dir.is_symlink() or link_dir.is_file():
                link_dir.unlink()
            else:
                shutil.rmtree(link_dir)
        except OSError as exc:  # noqa: BLE001
            logger.warning("No se pudo limpiar %s (%s).", link_dir, exc)
    try:
        if os.name == "nt":
            import subprocess

            subprocess.run(["cmd", "/c", "mklink", "/J", str(link_dir), str(target_dir)],
                           check=True, capture_output=True)
        else:
            os.symlink(target_dir, link_dir, target_is_directory=True)
        return link_dir
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo crear el enlace %s -> %s (%s). Se omite.",
                       link_dir.name, target_dir.name, exc)
        return None


# ---------------------------------------------------------------------------
# Selección
# ---------------------------------------------------------------------------
def _mean(block: dict | None) -> float | None:
    if not block:
        return None
    value = block.get("mean")
    return float(value) if isinstance(value, (int, float)) else None


def select_best_from_metrics(model_metrics: dict) -> tuple[str | None, list[dict]]:
    """Ordena los modelos por (F1-macro, F1-crítico) y devuelve (mejor, ranking)."""
    rows: list[dict] = []
    for name in MODEL_ORDER:
        entry = (model_metrics.get("models") or {}).get(name)
        if not entry:
            continue
        cv = entry.get("cv") or {}
        f1 = _mean(cv.get("f1_macro"))
        crit = _mean(cv.get("critical_f1"))
        if f1 is None:
            continue
        rows.append({
            "model": name,
            "subtask": entry.get("subtask"),
            "kind": entry.get("kind"),
            "f1_macro": f1,
            "f1_macro_std": (cv.get("f1_macro") or {}).get("std"),
            "f1_macro_ci": [(cv.get("f1_macro") or {}).get("ci_lower"), (cv.get("f1_macro") or {}).get("ci_upper")],
            "f1_micro": _mean(cv.get("f1_micro")) if "f1_micro" in cv else None,
            "critical_f1": crit,
            "external_f1_macro": (entry.get("external") or {}).get("f1_macro"),
            "test_f1_macro": (entry.get("reserved_test") or {}).get("f1_macro"),
            "status": entry.get("status", "completed"),
        })
    rows.sort(key=lambda r: ((r["f1_macro"] or 0.0), (r["critical_f1"] or 0.0)), reverse=True)
    best = rows[0]["model"] if rows else None
    for position, row in enumerate(rows, start=1):
        row["rank"] = position
    return best, rows


# ---------------------------------------------------------------------------
# Promoción y exportación
# ---------------------------------------------------------------------------
def _langflow_notes(name: str, source_dir: Path, metric_summary: dict) -> str:
    return f"""# Importar «{name}» en LangFlow

Modelo ganador **movido** desde `{paths.rel(source_dir)}` a `{paths.rel(paths.PRODUCTION_MODEL_DIR)}`
(única copia física; ``langflow_export/`` solo contiene estas notas).

## 1. Construir el nodo de inferencia
En LangFlow, añade un componente **HuggingFace / Custom Component** con este código:

```python
from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline

MODEL_PATH = "{paths.rel(paths.PRODUCTION_MODEL_DIR)}"  # ruta relativa a motor_ia/

_tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
_model = AutoModelForTokenClassification.from_pretrained(MODEL_PATH)
_ner = pipeline("ner", model=_model, tokenizer=_tokenizer,
                aggregation_strategy="simple", device=-1)

def detect(text: str):
    return [
        {{"type": e["entity_group"], "score": round(float(e["score"]), 4),
          "start": e["start"], "end": e["end"], "snippet": e["word"]}}
        for e in _ner(text)
    ]
```

## 2. Fijar el flow y el endpoint
- Expón `detect(text)` como salida del flow y publica el flow.
- Copia el **UUID del flow** a la variable de entorno `LANGFLOW_FLOW_ID` del motor de IA.
- El motor llama a `POST {{LANGFLOW_URL}}/api/v1/run/{{LANGFLOW_FLOW_ID}}`.

## 3. Métricas de referencia del modelo exportado
- F1-macro CV (ai4privacy es): {metric_summary.get('f1_macro')}
- F1 en entidades críticas: {metric_summary.get('critical_f1')}
- F1-macro test externo (mapa-eur-lex-pii): {metric_summary.get('external_f1_macro')}
"""


def promote_best(name: str, source_dir: str | Path, metric_summary: dict,
                 write_langflow_export: bool = True) -> dict:
    """Promueve el ganador con **una sola copia** de los pesos.

    - Los pesos se **mueven** desde ``source_dir`` a ``production_model/`` (única copia física).
    - ``best_model/`` se materializa como enlace a ``production_model/`` (nunca copia física).
    - ``langflow_export/`` guarda solo las notas de importación (el modelo vive en
      ``production_model/``).
    """
    source = Path(source_dir)
    prod_dir = move_model_artifacts(source, paths.PRODUCTION_MODEL_DIR)
    best_dir = _link_or_skip(paths.BEST_MODEL_DIR, paths.PRODUCTION_MODEL_DIR)

    export_dir = paths.LANGFLOW_EXPORT_DIR
    if write_langflow_export:
        export_dir.mkdir(parents=True, exist_ok=True)
        (export_dir / "README.md").write_text(
            _langflow_notes(name, source, metric_summary), encoding="utf-8"
        )

    entry = {
        "model": name,
        "source_dir": paths.rel(source),
        "best_model_dir": paths.rel(best_dir) if best_dir else None,
        "production_model_dir": paths.rel(prod_dir),
        "langflow_export": paths.rel(export_dir) if write_langflow_export else None,
        "metrics": metric_summary,
        "promoted_at": results_io.now_iso(),
    }
    results_io.set_registry(name, entry, best_model=name)
    logger.info("Modelo '%s' promovido: pesos MOVIDOS a production_model/; best_model/ por enlace.", name)
    return entry
