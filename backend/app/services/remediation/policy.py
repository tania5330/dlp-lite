from __future__ import annotations

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def should_quarantine(findings: list[dict], auto_quarantine: bool, min_severity: str = "high") -> bool:
    if not auto_quarantine:
        return False
    threshold = SEVERITY_ORDER.get(min_severity, 2)
    return any(SEVERITY_ORDER.get(f.get("severity", "low"), 0) >= threshold for f in findings)
