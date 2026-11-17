from __future__ import annotations

import logging
import os
from collections.abc import Iterator

from app.core.config import settings
from app.services.scanner.base import BaseScanner, ScannedFile

logger = logging.getLogger(__name__)


class DriveScanner(BaseScanner):
    """Escanea Google Drive mediante una cuenta de servicio.

    Requiere:

    * ``GOOGLE_CREDENTIALS_FILE``: ruta al JSON de la cuenta de servicio.
    * ``GOOGLE_DRIVE_FOLDER_ID`` o ``base_path`` con el ID de la carpeta raíz.

    Si no hay credenciales configuradas se registra una advertencia y no se
    devuelven archivos (el repositorio queda en estado ``skipped``).
    """

    SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

    def iter_files(self, base_path: str, config) -> Iterator[ScannedFile]:
        creds_file = settings.google_credentials_file
        folder_id = settings.google_drive_folder_id or base_path
        if not creds_file or not os.path.isfile(creds_file):
            logger.warning(
                "Google Drive sin credenciales (GOOGLE_CREDENTIALS_FILE); repositorio omitido."
            )
            return
        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build
        except ImportError:  # pragma: no cover
            logger.error("google-api-python-client no instalado; Drive omitido.")
            return

        max_bytes = int(getattr(config, "max_file_size_mb", 50) or 50) * 1024 * 1024
        credentials = service_account.Credentials.from_service_account_file(
            creds_file, scopes=self.SCOPES
        )
        service = build("drive", "v3", credentials=credentials, cache_discovery=False)

        try:
            yield from self._walk(service, folder_id, "", config, max_bytes)
        except Exception as exc:  # pragma: no cover - depende de Drive
            logger.error("Fallo escaneando Google Drive: %s", exc)

    def _walk(self, service, folder_id: str, prefix: str, config, max_bytes: int) -> Iterator[ScannedFile]:
        page_token = None
        query = f"'{folder_id}' in parents and trashed = false"
        while True:
            resp = service.files().list(
                q=query,
                fields="nextPageToken, files(id, name, mimeType, size, modifiedTime)",
                pageToken=page_token,
                pageSize=100,
            ).execute()
            for item in resp.get("files", []):
                name = item["name"]
                if item["mimeType"] == "application/vnd.google-apps.folder":
                    yield from self._walk(service, item["id"], f"{prefix}{name}/", config, max_bytes)
                    continue
                logical = f"{prefix}{name}"
                if self._is_excluded(logical, config) or not self._is_included(name, config):
                    continue
                if item.get("mimeType", "").startswith("application/vnd.google-apps"):
                    continue  # Documentos nativos de Google no exportables directamente
                size = int(item.get("size", 0) or 0)
                if size > max_bytes:
                    continue
                try:
                    content = service.files().get_media(fileId=item["id"]).execute()
                except Exception as exc:  # pragma: no cover
                    logger.warning("No se pudo descargar %s: %s", logical, exc)
                    continue
                yield ScannedFile(
                    path=f"gdrive://{logical}",
                    size=size,
                    content=content,
                )
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
