from __future__ import annotations

import io
import logging
import shutil
from pathlib import Path

import pytesseract
from pdf2image import convert_from_bytes
from pypdf import PdfReader

from app.core.config import settings

logger = logging.getLogger(__name__)


def _repo_root() -> Path:
    """Raíz del checkout (``<repo>``) cuando el backend corre desde el código.

    ``.../backend/app/services/extractors/pdf_ocr.py`` -> ``<repo>``.
    """
    return Path(__file__).resolve().parents[4]


def resolve_tesseract_cmd() -> str | None:
    """Ruta al ejecutable de Tesseract.

    Prioridad: (1) ``settings.tesseract_cmd`` explícito, (2) binario portable en
    ``<repo>/tools/tesseract/tesseract.exe``, (3) PATH del sistema. ``None`` si no
    se encuentra ninguno.
    """
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).is_file():
        return settings.tesseract_cmd
    portable = _repo_root() / "tools" / "tesseract" / "tesseract.exe"
    if portable.is_file():
        return str(portable)
    return shutil.which("tesseract")


def resolve_poppler_path() -> str | None:
    """Directorio que contiene ``pdftoppm`` (usado por ``pdf2image``).

    Prioridad: (1) ``settings.poppler_path`` explícito, (2) binario portable en
    ``<repo>/tools/poppler/<version>/Library/bin``, (3) PATH del sistema.
    """
    if settings.poppler_path and Path(settings.poppler_path).is_dir():
        return settings.poppler_path
    base = _repo_root() / "tools" / "poppler"
    if base.is_dir():
        for bin_dir in sorted(base.glob("*/Library/bin")):
            if (bin_dir / "pdftoppm.exe").is_file():
                return str(bin_dir)
    exe = shutil.which("pdftoppm")
    return str(Path(exe).parent) if exe else None


# Rutas resueltas una sola vez al importar el módulo.
_TESSERACT_CMD = resolve_tesseract_cmd()
if _TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = _TESSERACT_CMD
_POPPLER_PATH = resolve_poppler_path()


def native_ocr_available() -> bool:
    """``True`` si están disponibles Tesseract y poppler (portables o PATH)."""
    return _TESSERACT_CMD is not None and _POPPLER_PATH is not None


class PDFExtractor:
    MIN_NATIVE_CHARS = 40

    async def extract(
        self, content: bytes, *, dpi: int | None = None, max_pages: int | None = None,
        allow_ocr: bool = True,
    ) -> str:
        dpi = dpi or settings.ocr_dpi
        max_pages = max_pages or settings.ocr_max_pages
        text = self._extract_native(content, max_pages)
        if allow_ocr and len(text.strip()) < self.MIN_NATIVE_CHARS:
            logger.info("PDF sin capa de texto suficiente; aplicando OCR")
            text = self._extract_ocr(content, dpi=dpi, max_pages=max_pages)
        return text

    @staticmethod
    def _extract_native(content: bytes, max_pages: int) -> str:
        try:
            reader = PdfReader(io.BytesIO(content))
            parts = [(page.extract_text() or "") for page in reader.pages[:max_pages]]
            return "\n".join(parts)
        except Exception as exc:
            logger.warning("Fallo extracción nativa PDF: %s", exc)
            return ""

    @staticmethod
    def _extract_ocr(content: bytes, dpi: int, max_pages: int) -> str:
        if not _TESSERACT_CMD or not _POPPLER_PATH:
            logger.warning(
                "OCR no disponible: faltan binarios (Tesseract=%s, poppler=%s). "
                "Instale los portables en <repo>/tools o añádalos al PATH.",
                bool(_TESSERACT_CMD), bool(_POPPLER_PATH),
            )
            return ""
        try:
            images = convert_from_bytes(
                content, dpi=dpi, first_page=1, last_page=max_pages, poppler_path=_POPPLER_PATH,
            )
            lang = settings.ocr_lang or "spa+eng"
            return "\n".join(pytesseract.image_to_string(img, lang=lang) for img in images)
        except Exception as exc:
            logger.error("Fallo OCR PDF: %s", exc)
            return ""
