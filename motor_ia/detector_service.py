"""Servicio de inferencia del motor de IA de DLP-lite.

Responsabilidades
-----------------
1. Cargar **un único** modelo activo (singleton thread-safe) para no recargar pesos en
   cada re-ejecución de Streamlit. Desde `app.py` se envuelve además con
   ``@st.cache_resource`` (ver ``app.py``), de modo que la carga ocurre una sola vez
   por proceso/ sesión.
2. Predecir entidades PII sobre texto en español y normalizarlas al esquema de hallazgos
   que espera el backend de DLP-lite:
   ``{type, category, severity, snippet, confidence, source}``.
3. Permitir promover un modelo a producción "en caliente" (pestaña *Selección de modelo*).

Diseño de degradación (explícito, nunca silencioso)
---------------------------------------------------
El pipeline de ``transformers`` se construye de forma **diferida** la primera vez que se
usa. Si el modelo no puede cargarse (sin pesos, sin torch, GPU ausente…), NO se oculta el
error: se registra en el log y cada hallazgo se etiqueta con ``source="heuristic_fallback"``
para que el operador sepa que la predicción no proviene del modelo entrenado.
"""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

from config import settings

logger = logging.getLogger(__name__)

# Modelo ganador promovido por ``evaluate_and_select.py`` (registry.promote_best).
# Si existe, la inferencia usa ESTE artefacto entrenado en lugar del modelo base de HF.
_PRODUCTION_MODEL_DIR = Path(__file__).resolve().parent / "production_model"

# ---------------------------------------------------------------------------
# Mapeo de etiquetas del modelo (NER) -> taxonomía de DLP-lite.
# Cubre las convenciones habituales de los datasets PII en español
# (PER/PERSON, LOC, ORG, MISC, EMAIL, PHONE, ID, IBAN …).
# ---------------------------------------------------------------------------
ENTITY_MAP: dict[str, tuple[str, str, str]] = {
    "PER": ("person_name", "pii", "medium"),
    "PERSON": ("person_name", "pii", "medium"),
    "PERSONA": ("person_name", "pii", "medium"),
    "NOMBRE": ("person_name", "pii", "medium"),
    "LOC": ("location", "pii", "low"),
    "LOCATION": ("location", "pii", "low"),
    "GPE": ("location", "pii", "low"),
    "DIRECCION": ("address", "pii", "medium"),
    "ADDRESS": ("address", "pii", "medium"),
    "EMAIL": ("email", "pii", "medium"),
    "CORREO": ("email", "pii", "medium"),
    "PHONE": ("phone", "pii", "medium"),
    "TELEFONO": ("phone", "pii", "medium"),
    "TEL": ("phone", "pii", "medium"),
    "ID": ("national_id", "pii", "high"),
    "DNI": ("national_id", "pii", "high"),
    "NIE": ("national_id", "pii", "high"),
    "NIF": ("national_id", "pii", "high"),
    "CIF": ("company_id", "pii", "medium"),
    "PASSPORT": ("passport", "pii", "high"),
    "PASAPORTE": ("passport", "pii", "high"),
    "IBAN": ("iban", "financial", "high"),
    "BANK": ("iban", "financial", "high"),
    "CUENTA": ("iban", "financial", "high"),
    "CREDIT_CARD": ("credit_card", "financial", "critical"),
    "CARD": ("credit_card", "financial", "critical"),
    "TARJETA": ("credit_card", "financial", "critical"),
    "SSN": ("social_security", "pii", "high"),
    "NUSS": ("social_security", "pii", "high"),
    "SEGURIDAD_SOCIAL": ("social_security", "pii", "high"),
    "PASSWORD": ("password", "credentials", "critical"),
    "API_KEY": ("api_key", "credentials", "critical"),
    "TOKEN": ("token", "credentials", "critical"),
    "SECRET": ("secret", "credentials", "critical"),
}

# Severidad por categoría (fallback si la etiqueta no está en ENTITY_MAP).
CATEGORY_SEVERITY: dict[str, str] = {
    "pii": "medium",
    "credentials": "critical",
    "financial": "high",
}

# Heurísticas mínimas usadas SOLO cuando el modelo no está disponible.
# (Reflejan el motor Regex del backend para que la demo siga siendo utilizable.)
_HEURISTICS: list[tuple[str, str, str, re.Pattern[str]]] = [
    ("email", "pii", "medium", re.compile(r"[\w.\-+]+@[\w\-]+\.[\w.\-]+")),
    ("national_id", "pii", "high", re.compile(r"\b\d{8}[A-HJ-NP-TV-Z]\b")),
    ("phone", "pii", "medium", re.compile(r"\b(?:\+34\s?)?[679]\d{8}\b")),
    ("iban", "financial", "high", re.compile(r"\bES\d{2}\s?(?:\d{4}\s?){5}\b")),
    ("credit_card", "financial", "critical", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
]


@dataclass(slots=True)
class Finding:
    """Hallazgo normalizado al esquema de DLP-lite."""

    data_type: str
    category: str
    severity: str
    snippet: str
    confidence: float
    source: str = "local_model"

    def to_dict(self) -> dict:
        return asdict(self)


def _normalize_entity(label: str) -> tuple[str, str, str]:
    """Traduce una etiqueta del modelo a (data_type, category, severity)."""
    key = (label or "").upper().replace("B-", "").replace("I-", "").strip()
    if key in ENTITY_MAP:
        return ENTITY_MAP[key]
    category = "pii"
    if any(t in key for t in ("PASS", "KEY", "TOKEN", "SECRET", "CRED")):
        category = "credentials"
    elif any(t in key for t in ("IBAN", "CARD", "BANK", "CUENTA", "TARJETA")):
        category = "financial"
    return (key.lower() or "unknown", category, CATEGORY_SEVERITY[category])


class DetectorService:
    """Singleton que mantiene el modelo activo cargado en memoria."""

    _instance: "DetectorService | None" = None
    _instance_lock = threading.Lock()

    def __new__(cls) -> "DetectorService":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._lock = threading.Lock()
        self._pipeline = None
        self._loaded_model: str | None = None
        self._load_error: str | None = None
        self._active_model: str = settings.active_model
        self._initialized = True

    # ------------------------------------------------------------------ carga
    def load_model(self, model_name: str | None = None) -> None:
        """Carga (o recarga) el modelo indicado. Idempotente si ya está cargado.

        Prioriza el **modelo de producción** entrenado (``production_model/``) si existe;
        en caso contrario cae al modelo base de HuggingFace asociado al nombre.
        """
        name = model_name or self._active_model
        with self._lock:
            if self._pipeline is not None and self._loaded_model == name:
                return
            if (_PRODUCTION_MODEL_DIR / "config.json").exists():
                source = str(_PRODUCTION_MODEL_DIR)
            else:
                source = settings.base_models.get(name, name)
            try:
                from transformers import (  # import diferido: Streamlit arranca sin torch
                    AutoModelForTokenClassification,
                    AutoTokenizer,
                    pipeline as hf_pipeline,
                )

                tokenizer = AutoTokenizer.from_pretrained(source)
                model = AutoModelForTokenClassification.from_pretrained(source)
                self._pipeline = hf_pipeline(
                    "ner",
                    model=model,
                    tokenizer=tokenizer,
                    aggregation_strategy="simple",
                    device=-1,  # CPU por defecto; usar 0 para la primera GPU
                )
                self._loaded_model = name
                self._load_error = None
                logger.info("Modelo cargado: %s (origen: %s)", name, source)
            except Exception as exc:  # noqa: BLE001 - se propaga como estado explícito
                self._pipeline = None
                self._loaded_model = None
                self._load_error = f"{type(exc).__name__}: {exc}"
                logger.error("No se pudo cargar el modelo '%s' (origen: %s): %s", name, source, exc)

    def ensure_loaded(self) -> None:
        if self._pipeline is None:
            self.load_model()

    # --------------------------------------------------------------- inferencia
    def predict(self, text: str, *, threshold: float | None = None) -> list[Finding]:
        """Predice hallazgos PII sobre ``text``.

        Intenta primero con el modelo entrenado; si no está disponible usa el fallback
        heurístico (marcado en ``source``). Nunca lanza excepción por falta de modelo.
        """
        if not text or not text.strip():
            return []
        threshold = settings.confidence_threshold if threshold is None else threshold
        self.ensure_loaded()

        if self._pipeline is not None:
            return self._predict_with_model(text, threshold)
        logger.warning("Modelo no disponible (%s). Uso de fallback heurístico.", self._load_error)
        return self._predict_heuristic(text, threshold)

    def _predict_with_model(self, text: str, threshold: float) -> list[Finding]:
        findings: list[Finding] = []
        for ent in self._pipeline(text):  # type: ignore[misc]
            score = float(ent.get("score", 0.0))
            if score < threshold:
                continue
            data_type, category, severity = _normalize_entity(ent.get("entity_group", ""))
            snippet = (ent.get("word") or "").strip()[:200]
            findings.append(Finding(data_type, category, severity, snippet, round(score, 4)))
        return findings

    def _predict_heuristic(self, text: str, threshold: float) -> list[Finding]:
        findings: list[Finding] = []
        for data_type, category, severity, pattern in _HEURISTICS:
            for match in pattern.finditer(text):
                findings.append(
                    Finding(data_type, category, severity, match.group(0)[:200], 0.60,
                            source="heuristic_fallback")
                )
        return [f for f in findings if f.confidence >= threshold]

    # ------------------------------------------------------------------ estado
    def promote(self, model_name: str) -> dict:
        """Promueve ``model_name`` a producción (recarga diferida en el siguiente predict)."""
        with self._lock:
            self._active_model = model_name
            self._pipeline = None
            self._loaded_model = None
        logger.info("Modelo promovido a producción: %s", model_name)
        return {"active_model": model_name, "status": "promoted"}

    @property
    def active_model(self) -> str:
        return self._active_model

    @property
    def loaded_model(self) -> str | None:
        return self._loaded_model

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def is_ready(self) -> bool:
        return self._pipeline is not None

    def status(self) -> dict:
        return {
            "active_model": self._active_model,
            "loaded_model": self._loaded_model,
            "ready": self.is_ready(),
            "load_error": self._load_error,
        }


def get_detector() -> DetectorService:
    """Punto de acceso al singleton. Envolver con ``st.cache_resource`` desde app.py."""
    return DetectorService()
