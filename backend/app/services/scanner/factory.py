from __future__ import annotations

from app.services.scanner.base import BaseScanner
from app.services.scanner.drive_scanner import DriveScanner
from app.services.scanner.smb_scanner import SMBScanner


def get_scanner(repo_type: str) -> BaseScanner:
    """Devuelve el scanner adecuado según el tipo de repositorio."""
    t = (repo_type or "").lower()
    if t in {"drive", "google_drive", "gdrive"}:
        return DriveScanner()
    # "smb", "local", "filesystem" y cualquier valor por defecto usan el scanner SMB
    # (que también recorre rutas locales/montadas).
    return SMBScanner()
