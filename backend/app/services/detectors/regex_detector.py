from __future__ import annotations
from dataclasses import dataclass

from app.services.detectors.luhn import luhn_valid
from app.services.detectors.patterns import Pattern, all_patterns


@dataclass(slots=True)
class RegexHit:
    data_type: str
    category: str
    severity: str
    confidence: float
    snippet: str
    span: tuple[int, int]


def detect(text: str, custom_patterns: list[Pattern] | None = None) -> list[RegexHit]:
    patterns = all_patterns() + (custom_patterns or [])
    hits: list[RegexHit] = []
    for p in patterns:
        for m in p.regex.finditer(text):
            value = m.group(0)
            if p.name == "tarjeta_16":
                digits = "".join(ch for ch in value if ch.isdigit())
                if not luhn_valid(digits):
                    continue
            hits.append(RegexHit(
                data_type=p.name, category=p.category, severity=p.severity,
                confidence=p.confidence, snippet=value[:200], span=m.span(),
            ))
    return hits
