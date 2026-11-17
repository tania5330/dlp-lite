from __future__ import annotations
from pathlib import Path

BASE = Path("/opt/dlp-lite/reports")


class Storage:
    def __init__(self, base: Path | None = None) -> None:
        self.base = base or BASE
        self.base.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, content: bytes) -> str:
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def url_for(self, name: str) -> str:
        return f"/reports/{name}"
