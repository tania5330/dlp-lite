"""Modelos híbridos: reglas Regex (DLP-lite) + componentes neuronales/simbólicos.

Híbrido-1 = Regex (20 patrones de DLP-lite) + OpenMed-149M.
Híbrido-2 = cascada Regex -> spaCy (``es_core_news_lg``) -> BETO con votación ponderada.

Fusión: se agrupan los spans por tipo normalizado y se conserva, entre los solapados, el
de mayor confianza ponderada. Nunca se ocultan componentes: cada predicción híbrida expone
qué componente la produjo (``source``) para poder reportar el rendimiento por separado.
"""
from __future__ import annotations

import importlib.util
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- pesos
HYBRID_WEIGHTS: dict[str, float] = {
    "regex": 0.95,   # patrón estructural: altísima precisión
    "neural": 0.80,  # modelo fine-tuneado
    "spacy": 0.60,   # NER genérico: útil para nombres/lugares, más ruidoso
}

# Nombre del patrón DLP-lite -> tipo normalizado (mismo espacio que pipeline.labels)
REGEX_TYPE_MAP: dict[str, str] = {
    "dni_es": "national_id",
    "nie_es": "national_id",
    "nif_cif_es": "company_id",
    "pasaporte_es": "passport",
    "email": "email",
    "telefono_es": "phone",
    "direccion_es": "address",
    "fecha_nacimiento": "date_of_birth",
    "iban_es": "iban",
    "password_inline": "password",
    "aws_access_key": "api_key",
    "github_token": "token",
    "google_api_key": "api_key",
    "jwt": "token",
    "connection_string": "connection_string",
    "private_key_pem": "private_key",
    "tarjeta_16": "credit_card",
    "iban_generic": "iban",
    "nomina": "financial_document",
    "extracto_bancario": "financial_document",
}

# Etiquetas NER de spaCy -> tipo normalizado
SPACY_TYPE_MAP: dict[str, str] = {
    "PER": "person_name",
    "PERSON": "person_name",
    "LOC": "location",
    "GPE": "location",
    "ORG": "organization",
    "MISC": "misc",
}


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    pii_type: str
    score: float
    source: str


# --------------------------------------------------------------------------- regex
_DLP_PATTERNS_FILE = Path(__file__).resolve().parents[2] / "backend" / "app" / "services" / "detectors" / "patterns.py"


def load_dlp_patterns():
    """Carga los 20 patrones REALES de DLP-lite desde su archivo fuente.

    Se carga por ruta (sin importar el paquete ``app``) para evitar efectos colaterales
    de la inicialización del backend. Si el archivo no existe se lanza un error explícito
    (nunca se sustituye silenciosamente por una copia).
    """
    if not _DLP_PATTERNS_FILE.exists():
        raise FileNotFoundError(
            f"No se encontraron los patrones de DLP-lite en {_DLP_PATTERNS_FILE}. "
            "Los modelos híbridos requieren el motor Regex de DLP-lite."
        )
    spec = importlib.util.spec_from_file_location("dlp_lite_patterns", _DLP_PATTERNS_FILE)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"No se pudo cargar el módulo de patrones desde {_DLP_PATTERNS_FILE}")
    module = importlib.util.module_from_spec(spec)
    # ``patterns.py`` usa ``@dataclass``: debe estar en ``sys.modules`` ANTES de ejecutarse,
    # porque ``dataclasses`` resuelve ``cls.__module__`` a través de ``sys.modules``.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(spec.name, None)
        raise
    patterns = list(module.all_patterns())
    logger.info("Cargados %d patrones Regex de DLP-lite para los modelos híbridos.", len(patterns))
    return patterns


_PATTERNS_CACHE = None


def _patterns():
    global _PATTERNS_CACHE
    if _PATTERNS_CACHE is None:
        _PATTERNS_CACHE = load_dlp_patterns()
    return _PATTERNS_CACHE


def regex_spans(text: str) -> list[Span]:
    """Aplica los 20 patrones Regex de DLP-lite y normaliza el tipo detectado."""
    spans: list[Span] = []
    for pattern in _patterns():
        pii_type = REGEX_TYPE_MAP.get(pattern.name, pattern.category)
        for match in pattern.regex.finditer(text):
            start, end = match.span(1) if match.groups() else match.span(0)
            spans.append(Span(start, end, pii_type, float(pattern.confidence), "regex"))
    return spans


# --------------------------------------------------------------------------- spaCy
_NLP_CACHE = None
SPACY_MODEL = "es_core_news_lg"


def _spacy_nlp():
    global _NLP_CACHE
    if _NLP_CACHE is None:
        import spacy

        try:
            _NLP_CACHE = spacy.load(SPACY_MODEL)
        except OSError as exc:  # pragma: no cover - depende de la descarga del modelo
            raise RuntimeError(
                f"El modelo spaCy '{SPACY_MODEL}' no está instalado. "
                f"Ejecuta: python -m spacy download {SPACY_MODEL}. Detalle: {exc}"
            ) from exc
    return _NLP_CACHE


def spacy_spans(text: str) -> list[Span]:
    """Extrae entidades con spaCy (``es_core_news_lg``) y las normaliza."""
    nlp = _spacy_nlp()
    doc = nlp(text)
    spans: list[Span] = []
    for ent in doc.ents:
        pii_type = SPACY_TYPE_MAP.get(ent.label_, ent.label_.lower())
        spans.append(Span(ent.start_char, ent.end_char, pii_type, HYBRID_WEIGHTS["spacy"], "spacy"))
    return spans


# --------------------------------------------------------------------------- fusión
def _overlaps(a: Span, b: Span) -> bool:
    return a.start < b.end and b.start < a.end


def fuse_spans(spans: list[Span]) -> list[Span]:
    """Fusiona spans por tipo: entre solapados del tipo, gana la mayor confianza ponderada."""
    ordered = sorted(spans, key=lambda s: (-s.score, s.start, -(s.end - s.start)))
    accepted: list[Span] = []
    for candidate in ordered:
        if any(s.pii_type == candidate.pii_type and _overlaps(s, candidate) for s in accepted):
            continue
        accepted.append(candidate)
    return sorted(accepted, key=lambda s: (s.start, s.end))


def hybrid_predict(text: str, neural_fn=None, components: tuple[str, ...] = ("regex", "neural")) -> dict:
    """Ejecuta la cascada híbrida y devuelve la fusión más el desglose por componente.

    ``neural_fn``: callable ``text -> list[Span]`` con las predicciones del modelo neuronal.
    """
    breakdown: dict[str, list[Span]] = {}
    if "regex" in components:
        breakdown["regex"] = regex_spans(text)
    if "spacy" in components:
        breakdown["spacy"] = spacy_spans(text)
    if neural_fn is not None and ("neural" in components or "OpenMed" in components or "BETO" in components):
        breakdown["neural"] = neural_fn(text)

    all_spans = [span for spans in breakdown.values() for span in spans]
    fused = fuse_spans(all_spans)
    return {
        "spans": [(s.start, s.end, s.pii_type, s.score, s.source) for s in fused],
        "components": {name: [(s.start, s.end, s.pii_type, s.score, s.source) for s in spans]
                       for name, spans in breakdown.items()},
    }
