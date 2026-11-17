"""Genera el EDA REAL del dataset y sus figuras a 600 DPI.

Uso::

    python run_eda.py

Escribe:
- ``motor_ia/results/eda_summary.json``
- ``motor_ia/results/plots/eda_*.png`` (600 DPI)

Todas las cifras provienen de la descarga y el análisis reales del dataset; no hay datos
simulados.
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# Permite ejecutar el script desde cualquier directorio de trabajo.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import eda  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    summary = eda.build_eda_summary(write=True)

    dataset = summary["dataset"]
    print("=" * 78)
    print("EDA · subconjunto español de", dataset["name"])
    print("=" * 78)
    print(f"Documentos totales       : {dataset['total_documents']:,}")
    print(f"Particiones (doc)        : {dataset['sizes']}")
    print(f"Etiquetas distintas      : {summary['entities']['unique_labels']}")
    print(f"Entidades totales        : {summary['class_balance']['total_entity_occurrences']:,}")
    print(f"Longitud de texto (media): {summary['text_length']['mean']:.1f} caracteres")
    print(f"Textos duplicados        : {summary['duplicates']['exact_duplicate_texts']}")
    print(f"Test externo ({summary['external_dataset']['name']}): "
          f"{summary['external_dataset']['documents']} documentos es")
    print("-" * 78)
    print("Top tipos normalizados:")
    for label, count in list(summary["entities"]["normalized_type_counts"].items())[:10]:
        print(f"  {label:<18} {count:,}")
    print("=" * 78)
    print(json.dumps({"eda_summary": "motor_ia/results/eda_summary.json"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
