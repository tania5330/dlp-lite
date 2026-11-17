from __future__ import annotations

from app.services.detectors.regex_detector import RegexHit
from app.services.detectors.semantic import SemanticHit


def merge(regex_hits: list[RegexHit], semantic_hits: list[SemanticHit]) -> list[dict]:
    merged: list[dict] = []

    def _add(item: dict):
        for existing in merged:
            if existing["data_type"] == item["data_type"] and existing["snippet"] == item["snippet"]:
                if item["confidence"] > existing["confidence"]:
                    existing.update(item)
                return
        merged.append(item)

    for h in regex_hits:
        _add({"data_type": h.data_type, "category": h.category, "severity": h.severity,
              "confidence": h.confidence, "snippet": h.snippet, "source": "regex"})
    for h in semantic_hits:
        _add({"data_type": h.data_type, "category": h.category, "severity": h.severity,
              "confidence": h.confidence, "snippet": h.snippet, "source": h.source})
    return merged
