"""Paquete ``pipeline`` del motor de IA de DLP-lite.

Contiene la lógica REAL de datos, entrenamiento, validación cruzada anidada,
métricas, pruebas estadísticas, gráficos y registro de modelos.

Regla de oro del proyecto: aquí NO se inventa ningún dato. Todas las métricas
provienen de ejecuciones reales y se persisten inmediatamente en disco
(``motor_ia/results/``) al terminar cada fold.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Raíz del motor de IA (motor_ia/) en sys.path para poder importar ``config`` e
# ``integrations`` desde cualquier directorio de trabajo.
MOTOR_IA_ROOT = str(Path(__file__).resolve().parents[1])
if MOTOR_IA_ROOT not in sys.path:
    sys.path.insert(0, MOTOR_IA_ROOT)
