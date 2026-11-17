from __future__ import annotations

import fnmatch
import os
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(slots=True)
class ScannedFile:
    """Descriptor de un archivo descubierto por un scanner."""

    path: str                       # ruta lógica almacenada en base de datos
    size: int = 0
    last_modified: datetime | None = None
    local_path: str | None = None   # ruta legible en el filesystem local
    content: bytes | None = None    # contenido en memoria (p. ej. Google Drive)


class BaseScanner(ABC):
    """Interfaz común de los scanners de repositorios."""

    @abstractmethod
    def iter_files(self, base_path: str, config) -> Iterator[ScannedFile]:
        """Recorre el repositorio devolviendo los archivos candidatos."""
        raise NotImplementedError

    @staticmethod
    def read(scanned: ScannedFile) -> bytes:
        if scanned.content is not None:
            return scanned.content
        if scanned.local_path:
            return Path(scanned.local_path).read_bytes()
        return b""

    @staticmethod
    def _is_included(name: str, config) -> bool:
        include = list(getattr(config, "include_extensions", None) or [])
        if include:
            ext = os.path.splitext(name)[1].lower()
            if ext not in [e.lower() for e in include]:
                return False
        return True

    @staticmethod
    def _is_excluded(path: str, config) -> bool:
        globs = list(getattr(config, "exclude_globs", None) or [])
        base = os.path.basename(path)
        return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(base, g) for g in globs)

    @staticmethod
    def _mtime(path: str) -> datetime | None:
        try:
            return datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
        except OSError:
            return None
