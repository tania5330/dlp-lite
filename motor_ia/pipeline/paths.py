"""Rutas absolutas de artefactos del motor de IA.

Todas las rutas se derivan de la ubicación real de este archivo para que los scripts
funcionen con cualquier directorio de trabajo (requisito: "ruta absoluta en el código").
"""
from __future__ import annotations

from pathlib import Path

# pipeline/paths.py -> parents[1] == motor_ia/
MOTOR_IA_ROOT: Path = Path(__file__).resolve().parents[1]

RESULTS_DIR: Path = MOTOR_IA_ROOT / "results"
PLOTS_DIR: Path = RESULTS_DIR / "plots"
PREDICTIONS_DIR: Path = RESULTS_DIR / "predictions"
CHECKPOINTS_DIR: Path = MOTOR_IA_ROOT / "checkpoints"
OPTUNA_DIR: Path = MOTOR_IA_ROOT / "optuna_studies"
ARTIFACTS_DIR: Path = MOTOR_IA_ROOT / "artifacts"
BEST_MODEL_DIR: Path = MOTOR_IA_ROOT / "best_model"
PRODUCTION_MODEL_DIR: Path = MOTOR_IA_ROOT / "production_model"
LANGFLOW_EXPORT_DIR: Path = MOTOR_IA_ROOT / "langflow_export"
EXPORTS_DIR: Path = MOTOR_IA_ROOT / "results" / "tables"
DATASETS_DIR: Path = MOTOR_IA_ROOT / "datasets"


def ensure_dirs() -> None:
    """Crea el árbol de directorios de salida (idempotente)."""
    for directory in (
        RESULTS_DIR,
        PLOTS_DIR,
        PREDICTIONS_DIR,
        CHECKPOINTS_DIR,
        OPTUNA_DIR,
        ARTIFACTS_DIR,
        DATASETS_DIR,
        EXPORTS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def result_path(filename: str) -> Path:
    """Ruta absoluta de un archivo dentro de ``results/``."""
    return RESULTS_DIR / filename


def rel(path: Path | str) -> str:
    """Devuelve la ruta relativa a ``motor_ia/`` (portable en los JSON de resultados)."""
    try:
        return str(Path(path).resolve().relative_to(MOTOR_IA_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)
