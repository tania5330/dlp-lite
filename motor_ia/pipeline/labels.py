"""Taxonomía de etiquetas PII y su normalización entre datasets.

Problema
--------
Los dos datasets usan taxonomías incompatibles:

- ``ai4privacy/pii-masking-400k`` (es) usa etiquetas "planas" tipo ``GIVENNAME``,
  ``IDCARDNUM``, ``CREDITCARDNUMBER`` … (17 etiquetas observadas en el subconjunto es).
- ``piimb/mapa-eur-lex-pii`` (es) usa etiquetas tipo ``first_name``, ``last_name``,
  ``date``, ``occupation``, ``unique_id`` … (12 etiquetas en el subconjunto es).

Para poder comparar modelos de familias distintas (neuronales puros vs híbridos) y para
poder medir el rendimiento en el dataset externo, se define una **taxonomía normalizada**
(la que consume DLP-lite) y dos mapas de traducción.

Métrica primaria
----------------
La métrica de selección (F1-macro) se calcula SIEMPRE sobre los tipos normalizados con
emparejamiento por *span* de caracteres, porque es la única comparable entre todas las
familias de modelos. La métrica seqeval (token-level sobre etiquetas ai4privacy) se
reporta como secundaria y solo es comparable dentro de la familia neuronal/híbrida.
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Taxonomía normalizada (= esquema de hallazgos de DLP-lite)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PiiType:
    pii_type: str
    category: str
    severity: str


# ai4privacy label -> tipo normalizado
AI4_TO_NORMAL: dict[str, PiiType] = {
    "GIVENNAME": PiiType("person_name", "pii", "medium"),
    "SURNAME": PiiType("person_name", "pii", "medium"),
    "CITY": PiiType("location", "pii", "low"),
    "STREET": PiiType("address", "pii", "medium"),
    "BUILDINGNUM": PiiType("address", "pii", "medium"),
    "ZIPCODE": PiiType("address", "pii", "low"),
    "EMAIL": PiiType("email", "pii", "medium"),
    "USERNAME": PiiType("username", "pii", "medium"),
    "TELEPHONENUM": PiiType("phone", "pii", "medium"),
    "IDCARDNUM": PiiType("national_id", "pii", "high"),
    "ACCOUNTNUM": PiiType("bank_account", "financial", "high"),
    "DATEOFBIRTH": PiiType("date_of_birth", "pii", "medium"),
    "CREDITCARDNUMBER": PiiType("credit_card", "financial", "critical"),
    "SOCIALNUM": PiiType("social_security", "pii", "high"),
    "DRIVERLICENSENUM": PiiType("driver_license", "pii", "high"),
    "PASSWORD": PiiType("password", "credentials", "critical"),
    "TAXNUM": PiiType("tax_id", "pii", "high"),
}

# mapa-eur-lex-pii es label -> tipo normalizado
MAPA_TO_NORMAL: dict[str, PiiType] = {
    "first_name": PiiType("person_name", "pii", "medium"),
    "last_name": PiiType("person_name", "pii", "medium"),
    "date": PiiType("date_of_birth", "pii", "medium"),
    "occupation": PiiType("occupation", "pii", "low"),
    "employer": PiiType("organization", "pii", "low"),
    "education_level": PiiType("education_level", "pii", "low"),
    "title": PiiType("title", "pii", "low"),
    "unique_id": PiiType("unique_id", "pii", "medium"),
    "age": PiiType("age", "pii", "medium"),
    "url": PiiType("url", "pii", "low"),
    "nationality": PiiType("nationality", "pii", "low"),
    "race_ethnicity": PiiType("race_ethnicity", "pii", "high"),
}

# Tipos normalizados que el corpus de entrenamiento NO cubre -> no evaluables por el modelo.
# (El modelo nunca aprenderá a emitirlos porque no existen en ai4privacy.)
MAPA_NON_EVALUABLE_TYPES: frozenset[str] = frozenset(
    {
        "occupation",
        "organization",
        "education_level",
        "title",
        "unique_id",
        "age",
        "url",
        "nationality",
        "race_ethnicity",
    }
)

# Entidades consideradas CRÍTICAS (criterio de desempate en la selección).
# Se expresan en etiquetas ai4privacy para poder computarlas en la CV.
CRITICAL_AI4_LABELS: tuple[str, ...] = (
    "IDCARDNUM",
    "SOCIALNUM",
    "CREDITCARDNUMBER",
    "PASSWORD",
    "ACCOUNTNUM",
    "TAXNUM",
    "DRIVERLICENSENUM",
)

# Identificadores estructurados mencionados explícitamente en el reporte como
# "No evaluable" en mapa-eur-lex-pii.
NOT_IN_MAPA_TYPES: tuple[str, ...] = (
    "national_id",
    "iban",
    "credit_card",
    "password",
    "api_key",
    "bank_account",
    "social_security",
)


def normalize_ai4(label: str) -> PiiType:
    """Normaliza una etiqueta ai4privacy (admite prefijos B-/I-)."""
    key = (label or "").upper()
    for prefix in ("B-", "I-", "U-", "L-"):
        if key.startswith(prefix):
            key = key[len(prefix):]
            break
    return AI4_TO_NORMAL.get(key, PiiType(key.lower() or "unknown", "pii", "medium"))


def normalize_mapa(label: str) -> PiiType:
    """Normaliza una etiqueta de mapa-eur-lex-pii."""
    return MAPA_TO_NORMAL.get((label or "").lower(), PiiType((label or "").lower() or "unknown", "pii", "low"))


def ai4_label_list() -> list[str]:
    """Etiquetas ai4privacy ordenadas (determinista) para construir el espacio BIO."""
    return sorted(AI4_TO_NORMAL)


def bio_labels(label_list: list[str]) -> list[str]:
    """Construye la lista BIO (``O``, ``B-X``, ``I-X`` …) a partir de las etiquetas."""
    labels = ["O"]
    for label in label_list:
        labels.extend([f"B-{label}", f"I-{label}"])
    return labels


def merge_spans(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Ordena y elimina spans solapados (se conserva el primero por posición/duración).

    ``spans`` = lista de ``(start, end, label)`` en offsets de carácter.
    """
    ordered = sorted(spans, key=lambda s: (s[0], -(s[1] - s[0])))
    kept: list[tuple[int, int, str]] = []
    for start, end, label in ordered:
        if end <= start:
            continue
        if kept and start < kept[-1][1]:
            # solape: se conserva el span más largo ya aceptado
            continue
        kept.append((start, end, label))
    return kept


def spans_from_privacy_mask(mask: list[dict]) -> list[tuple[int, int, str]]:
    """Convierte ``privacy_mask`` (ai4privacy) en spans ``(start, end, label)`` limpios."""
    spans = [(int(e["start"]), int(e["end"]), str(e["label"])) for e in mask]
    return merge_spans(spans)


def spans_from_entities(entities: list[dict]) -> list[tuple[int, int, str]]:
    """Convierte ``entities`` (mapa-eur-lex-pii) en spans ``(start, end, label)`` limpios."""
    spans = [(int(e["start"]), int(e["end"]), str(e["label"])) for e in entities]
    return merge_spans(spans)
