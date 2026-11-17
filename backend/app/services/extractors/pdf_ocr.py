from __future__ import annotations

import io
import logging

import pytesseract
from pdf2image import convert_from_bytes
from pypdf import PdfReader

from app.core.config import settings

logger = logging.getLogger(__name__)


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
        try:
            images = convert_from_bytes(content, dpi=dpi, first_page=1, last_page=max_pages)
            lang = settings.ocr_lang or "spa+eng"
            return "\n".join(pytesseract.image_to_string(img, lang=lang) for img in images)
        except Exception as exc:
            logger.error("Fallo OCR PDF: %s", exc)
            return ""
