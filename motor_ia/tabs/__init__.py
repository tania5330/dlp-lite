"""Pestañas de la aplicación Streamlit del motor de IA de DLP-lite.

Cada módulo expone una función ``render()`` sin estado global, de modo que ``app.py``
pueda invocarla dentro de cada ``st.tab``. Toda la persistencia de UI se guarda en
``st.session_state`` (patrón requerido por el modelo de re-ejecución de Streamlit).
"""
from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

__all__ = [
    "eda",
    "training",
    "hyperparameters",
    "model_selection",
    "cross_validation",
    "statistics",
    "reports",
    "inference",
]
