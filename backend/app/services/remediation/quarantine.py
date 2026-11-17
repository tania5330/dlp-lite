from __future__ import annotations

import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


class QuarantineService:
    """Mueve archivos a una zona de cuarentena y permite restaurarlos."""

    def __init__(self, base_dir: str | None = None) -> None:
        self.base = Path(base_dir or settings.quarantine_dir)
        self.base.mkdir(parents=True, exist_ok=True)

    def move(self, src: str, org_id: int) -> str:
        src_path = Path(src)
        if not src_path.exists():
            raise FileNotFoundError(f"No existe el archivo a poner en cuarentena: {src}")
        dst_dir = self.base / str(org_id)
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / src_path.name
        if dst.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            dst = dst_dir / f"{src_path.stem}_{stamp}{src_path.suffix}"
        shutil.move(str(src_path), str(dst))
        logger.info("Movido a cuarentena: %s -> %s", src, dst)
        return str(dst)

    def restore(self, quarantined_path: str, original_path: str) -> None:
        src = Path(quarantined_path)
        if not src.exists():
            raise FileNotFoundError(f"No existe en cuarentena: {quarantined_path}")
        dst = Path(original_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        logger.info("Restaurado desde cuarentena: %s -> %s", src, dst)
