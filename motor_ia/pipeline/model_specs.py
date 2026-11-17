"""Especificación de los 5 modelos a entrenar (3 neuronales + 2 híbridos).

Los identificadores de HuggingFace corresponden a los exigidos por el prompt. Si el
identificador principal no existe o falla al descargar, se documenta el error y se
sustituye por ``fallback_hf_id`` (familia equivalente), tal y como exige el enunciado.

Sub-tareas (modo de ejecución obligatorio, una por modelo):
    A -> OpenMed       (token classification)
    B -> BETO          (token classification)
    C -> BardsAI       (token classification)
    D -> Hibrido-1     (Regex DLP-lite + OpenMed)
    E -> Hibrido-2     (Regex DLP-lite + spaCy es_core_news_lg + BETO)
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ModelSpec:
    name: str
    subtask: str
    kind: str  # "token_classification" | "hybrid"
    hf_id: str
    fallback_hf_id: str | None = None
    components: tuple[str, ...] = ()
    notes: str = ""

    @property
    def is_hybrid(self) -> bool:
        return self.kind == "hybrid"

    @property
    def neural_component(self) -> str | None:
        """Modelo neuronal base que entrena el modelo híbrido (None si no aplica)."""
        for component in self.components:
            if component in MODEL_SPECS and not MODEL_SPECS[component].is_hybrid:
                return component
        return None


MODEL_SPECS: dict[str, ModelSpec] = {
    "OpenMed": ModelSpec(
        name="OpenMed",
        subtask="A",
        kind="token_classification",
        hf_id="OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1",
        fallback_hf_id="OpenMed/OpenMed-NER-PII-Es-MedRoBERTa",
        notes="F1 base de referencia 0.8732 en ai4privacy español.",
    ),
    "BETO": ModelSpec(
        name="BETO",
        subtask="B",
        kind="token_classification",
        hf_id="dccuchile/bert-base-spanish-wwm-cased",
        fallback_hf_id="dccuchile/bert-base-spanish-wwm-uncased",
        notes="Fine-tuning desde cero para token classification.",
    ),
    "BardsAI": ModelSpec(
        name="BardsAI",
        subtask="C",
        kind="token_classification",
        hf_id="BardsAI/eu-pii-anonimization-multilang-v2",
        fallback_hf_id="BardsAI/ner-spanish-base",
        notes="XLM-RoBERTa multilingüe con español nativo.",
    ),
    "Hibrido-1": ModelSpec(
        name="Hibrido-1",
        subtask="D",
        kind="hybrid",
        hf_id="OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1",
        fallback_hf_id="OpenMed/OpenMed-NER-PII-Es-MedRoBERTa",
        components=("regex", "OpenMed"),
        notes="Regex DLP-lite (20 patrones) + OpenMed. Fusión por (tipo, span).",
    ),
    "Hibrido-2": ModelSpec(
        name="Hibrido-2",
        subtask="E",
        kind="hybrid",
        hf_id="dccuchile/bert-base-spanish-wwm-cased",
        fallback_hf_id="dccuchile/bert-base-spanish-wwm-uncased",
        components=("regex", "spacy", "BETO"),
        notes="Cascada Regex -> spaCy es_core_news_lg -> BETO con votación ponderada.",
    ),
}

# Orden de ejecución por sub-tarea.
SUBTASK_ORDER: tuple[str, ...] = ("A", "B", "C", "D", "E")
MODEL_ORDER: tuple[str, ...] = ("OpenMed", "BETO", "BardsAI", "Hibrido-1", "Hibrido-2")


def get_spec(name: str) -> ModelSpec:
    """Devuelve la especificación por nombre; error explícito si no existe."""
    if name not in MODEL_SPECS:
        raise KeyError(f"Modelo desconocido: {name!r}. Disponibles: {list(MODEL_SPECS)}")
    return MODEL_SPECS[name]


def spec_by_subtask(subtask: str) -> ModelSpec:
    """Devuelve la especificación por letra de sub-tarea (A-E)."""
    for spec in MODEL_SPECS.values():
        if spec.subtask == subtask.upper():
            return spec
    raise KeyError(f"Sub-tarea desconocida: {subtask!r}. Disponibles: {list(SUBTASK_ORDER)}")
