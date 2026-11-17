from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.core.config import settings
from app.services.extractors.pdf_ocr import PDFExtractor
from app.services.detectors.regex_detector import detect as regex_detect

router = APIRouter(prefix="/internal", tags=["internal"])


def _check_token(x_internal_token: str | None = Header(default=None)) -> None:
    if x_internal_token != settings.dlp_internal_token:
        raise HTTPException(status_code=401, detail="Token interno inválido")


class ExtractPDFRequest(BaseModel):
    b64: str
    dpi: int = 200
    max_pages: int = 30


class DetectRequest(BaseModel):
    text: str


@router.post("/extract-pdf")
async def extract_pdf(payload: ExtractPDFRequest, _=Depends(_check_token)):
    content = base64.b64decode(payload.b64)
    text = await PDFExtractor().extract(content, dpi=payload.dpi, max_pages=payload.max_pages)
    return {"text": text, "needs_ocr": len(text.strip()) < 40}


@router.post("/detect")
async def detect_endpoint(payload: DetectRequest, _=Depends(_check_token)):
    hits = regex_detect(payload.text)
    return {"hits": [
        {"data_type": h.data_type, "category": h.category, "severity": h.severity,
         "confidence": h.confidence, "snippet": h.snippet}
        for h in hits
    ]}
