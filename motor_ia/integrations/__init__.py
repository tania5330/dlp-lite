"""Paquete de integraciones externas del motor de IA de DLP-lite.

Contiene los clientes hacia:
- n8n      (orquestación de flujos humanos por webhooks)
- LangFlow (examen semántico con LLM)
- DLP-lite (backend consumidor de /detect)

Este ``__init__`` sólo realiza el *bootstrap* de rutas para permitir
``import config`` / ``import detector_service`` con independencia del CWD desde el
que se importe el paquete.
"""
from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

__all__ = ["n8n_client", "langflow_client", "dlp_backend_client", "resilience"]
