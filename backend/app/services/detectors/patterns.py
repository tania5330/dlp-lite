from __future__ import annotations
import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pattern:
    name: str
    category: str
    regex: re.Pattern
    severity: str
    confidence: float


def _c(p: str) -> re.Pattern:
    return re.compile(p, re.IGNORECASE | re.MULTILINE)


PATTERNS: list[Pattern] = [
    Pattern("dni_es", "pii", _c(r"\b\d{8}[A-HJ-NP-TV-Z]\b"), "high", 0.90),
    Pattern("nie_es", "pii", _c(r"\b[XYZ]\d{7}[A-HJ-NP-TV-Z]\b"), "high", 0.90),
    Pattern("nif_cif_es", "pii", _c(r"\b[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]\b"), "high", 0.85),
    Pattern("pasaporte_es", "pii", _c(r"\b(?:pasaporte|passport)\s*(?:n[°ºo]?|n[uú]m(?:ero)?|no\.?)?\s*[:#]?\s*([A-Z]{2,3}\d{6,7})\b"), "high", 0.80),
    Pattern("email", "pii", _c(r"\b[\w.+-]+@[\w-]+\.[\w.-]{2,}\b"), "medium", 0.85),
    Pattern("telefono_es", "pii", _c(r"\b(?:\+34[\s-]?)?[6789]\d{8}\b"), "medium", 0.75),
    Pattern("direccion_es", "pii",
            _c(r"\b(?:calle|c/|avenida|avda\.?|av\.?|plaza|paseo|carretera|ctra\.?|camino|ronda|traves[ií]a|urbanizaci[oó]n)\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.\s]{2,50}?,?\s*\d{1,4}\b"),
            "medium", 0.70),
    Pattern("fecha_nacimiento", "pii",
            _c(r"\b(?:fecha\s+de\s+nacimiento|f\.?\s*nac\.?|nacido\s+el|fecha\s+nac\.?)\s*[:=]?\s*(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4})\b"),
            "medium", 0.80),
    Pattern("iban_es", "pii", _c(r"\bES\d{2}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{2}[\s-]?\d{10}\b"), "high", 0.92),
    Pattern("password_inline", "credentials", _c(r"(?i)\b(?:password|passwd|pwd|contrase[ñn]a)\s*[:=]\s*['\"]?([^\s'\"]{6,})"), "critical", 0.80),
    Pattern("aws_access_key", "credentials", _c(r"\bAKIA[0-9A-Z]{16}\b"), "critical", 0.98),
    Pattern("github_token", "credentials", _c(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "critical", 0.98),
    Pattern("google_api_key", "credentials", _c(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "critical", 0.97),
    Pattern("jwt", "credentials", _c(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "high", 0.85),
    Pattern("connection_string", "credentials", _c(r"(?i)\b(?:mongodb|postgres|postgresql|mysql|redis|amqp)://[^\s'\"]+"), "critical", 0.90),
    Pattern("private_key_pem", "credentials", _c(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "critical", 0.99),
    Pattern("tarjeta_16", "financial", _c(r"\b(?:\d[ -]?){13,19}\b"), "critical", 0.60),
    Pattern("iban_generic", "financial", _c(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"), "high", 0.80),
    Pattern("nomina", "financial",
            _c(r"\b(?:n[oó]mina|salario\s+base|sueldo\s+bruto|bruto\s+anual|retenci[oó]n\s+(?:de\s+)?irpf|l[ií]quido\s+a\s+percibir)\b"),
            "high", 0.75),
    Pattern("extracto_bancario", "financial",
            _c(r"\b(?:extracto\s+(?:bancario|de\s+cuenta)|movimientos\s+bancarios|saldo\s+(?:contable|disponible)|n[uú]mero\s+de\s+cuenta)\b"),
            "medium", 0.70),
]


def all_patterns() -> list[Pattern]:
    return list(PATTERNS)


def patterns_by_category() -> dict[str, list[Pattern]]:
    out: dict[str, list[Pattern]] = {}
    for p in PATTERNS:
        out.setdefault(p.category, []).append(p)
    return out
