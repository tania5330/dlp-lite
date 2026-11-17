from __future__ import annotations

from app.services.extractors.docx_extractor import extract_docx
from app.services.extractors.pdf_ocr import PDFExtractor
from app.services.extractors.spreadsheet import extract_spreadsheet
from app.services.extractors.txt_extractor import extract_txt


async def extract_text(
    content: bytes, mime: str, filename: str = "", *, allow_ocr: bool = True,
    dpi: int | None = None, max_pages: int | None = None,
) -> str:
    m = (mime or "").lower()
    f = (filename or "").lower()
    if "pdf" in m or f.endswith(".pdf"):
        return await PDFExtractor().extract(
            content, dpi=dpi, max_pages=max_pages, allow_ocr=allow_ocr
        )
    if "word" in m or f.endswith(".docx"):
        return extract_docx(content)
    if "sheet" in m or "excel" in m or f.endswith(".xlsx") or f.endswith(".xls") or f.endswith(".csv"):
        return extract_spreadsheet(content, filename)
    return extract_txt(content)
