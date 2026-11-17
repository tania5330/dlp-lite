from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from urllib.parse import urlparse

from app.services.scanner.base import BaseScanner, ScannedFile

logger = logging.getLogger(__name__)


class SMBScanner(BaseScanner):
    """Escanea recursos SMB.

    Soporta dos modalidades:

    * **Ruta montada / local** (recomendado en despliegue Docker): el recurso SMB
      se monta en el contenedor (p. ej. ``/mnt/shares/finanzas`` o una ruta UNC
      ``\\\\servidor\\share`` accesible por el sistema operativo) y se recorre el
      sistema de archivos directamente.
    * **URL ``smb://usuario:clave@host/share/ruta``**: se usa ``smbclient`` si está
      disponible. Si no lo está, se registra una advertencia y se devuelve vacío.
    """

    def iter_files(self, base_path: str, config) -> Iterator[ScannedFile]:
        if base_path.lower().startswith("smb://"):
            yield from self._iter_smb_url(base_path, config)
            return
        yield from self._iter_filesystem(base_path, config)

    def _iter_filesystem(self, base_path: str, config) -> Iterator[ScannedFile]:
        max_bytes = int(getattr(config, "max_file_size_mb", 50) or 50) * 1024 * 1024
        if not os.path.isdir(base_path):
            logger.warning("Repositorio SMB no accesible o inexistente: %s", base_path)
            return
        for root, dirs, files in os.walk(base_path):
            dirs[:] = [d for d in dirs if not self._is_excluded(os.path.join(root, d), config)]
            for name in files:
                full = os.path.join(root, name)
                if self._is_excluded(full, config) or not self._is_included(name, config):
                    continue
                try:
                    size = os.path.getsize(full)
                except OSError:
                    continue
                if size > max_bytes:
                    logger.info("Omitido por tamaño (%s bytes): %s", size, full)
                    continue
                yield ScannedFile(
                    path=full,
                    size=size,
                    last_modified=self._mtime(full),
                    local_path=full,
                )

    def _iter_smb_url(self, url: str, config) -> Iterator[ScannedFile]:
        parsed = urlparse(url)
        host = parsed.hostname
        share = (parsed.path or "/").strip("/").split("/")[0]
        sub_path = "/".join((parsed.path or "").strip("/").split("/")[1:])
        username = parsed.username
        password = parsed.password
        try:
            import smbclient  # type: ignore
        except ImportError:
            logger.warning(
                "smbprotocol/smbclient no instalado; no se puede escanear %s. "
                "Monte el recurso y use una ruta local.", url
            )
            return

        max_bytes = int(getattr(config, "max_file_size_mb", 50) or 50) * 1024 * 1024
        pattern = os.path.join(sub_path, "**", "*") if sub_path else "**/*"
        try:
            smbclient.register_session(host, username=username, password=password)
            for entry in smbclient.glob(os.path.join("\\\\", host, share, pattern), recursive=True):
                if not os.path.isfile(entry):
                    continue
                name = os.path.basename(entry)
                if self._is_excluded(entry, config) or not self._is_included(name, config):
                    continue
                try:
                    size = smbclient.stat(entry).st_size
                except OSError:
                    continue
                if size > max_bytes:
                    continue
                yield ScannedFile(
                    path=f"smb://{host}/{share}/" + os.path.relpath(entry, os.path.join("\\\\", host, share)).replace("\\", "/"),
                    size=size,
                    content=smbclient.open_file(entry, mode="rb").read(),
                )
        except Exception as exc:  # pragma: no cover - depende del entorno SMB
            logger.error("Fallo escaneando SMB %s: %s", url, exc)
