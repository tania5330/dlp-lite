from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.security import get_current_user
from app.integrations.llm_router import LLMRouter
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, VoiceResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])

_SYSTEM = {
    "es": (
        "Eres el asistente del sistema DLP-Lite, una plataforma de prevención de fuga de "
        "información (Data Loss Prevention) para PYMEs. Ayudas a los usuarios a interpretar "
        "hallazgos de datos sensibles (PII, credenciales, datos financieros), entender la "
        "cuarentena y remediación, generar reportes y aplicar buenas prácticas de seguridad. "
        "Responde en español, de forma concisa, clara y profesional. Si no tienes datos "
        "concretos del sistema, ofrece orientación general y no inventes cifras."
    ),
    "en": (
        "You are the assistant for the DLP-Lite system, a Data Loss Prevention platform for "
        "SMBs. You help users interpret findings of sensitive data (PII, credentials, financial "
        "data), understand quarantine and remediation, generate reports, and apply security best "
        "practices. Answer in English, concisely, clearly and professionally. If you do not have "
        "concrete system data, give general guidance and never invent figures."
    ),
}

_FALLBACK = {
    "es": (
        "El asistente todavía no tiene configurado un proveedor de IA. Agrega una "
        "GEMINI_API_KEY válida en el archivo .env del backend para habilitar las respuestas."
    ),
    "en": (
        "The assistant does not yet have an AI provider configured. Add a valid "
        "GEMINI_API_KEY to the backend .env file to enable responses."
    ),
}

_VOICE_ERROR = {
    "es": "No se pudo transcribir el audio. Verifica la GEMINI_API_KEY o intenta de nuevo.",
    "en": "Could not transcribe the audio. Check the GEMINI_API_KEY or try again.",
}


def _system(locale: str) -> str:
    return _SYSTEM.get(locale, _SYSTEM["es"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, _: User = Depends(get_current_user)):
    router_llm = LLMRouter()
    messages = [m.model_dump() for m in payload.messages]
    reply = await router_llm.chat(messages, system=_system(payload.locale))
    if reply is None:
        return ChatResponse(reply=_FALLBACK.get(payload.locale, _FALLBACK["es"]), provider=None)
    return ChatResponse(reply=reply, provider="gemini" if _has_gemini() else None)


@router.post("/voice", response_model=VoiceResponse)
async def chat_voice(
    file: UploadFile = File(...),
    locale: str = Form("es"),
    history: str | None = Form(None),
    _: User = Depends(get_current_user),
):
    """Transcribe audio (STT) y responde con el asistente en un solo paso."""
    lang = locale if locale in _SYSTEM else "es"
    audio = await file.read()
    mime = file.content_type or "audio/webm"

    router_llm = LLMRouter()
    transcript = await router_llm.transcribe(audio, mime)
    if not transcript:
        return VoiceResponse(transcript=None, reply=_VOICE_ERROR.get(lang, _VOICE_ERROR["es"]))

    messages: list[dict] = []
    if history:
        try:
            parsed = json.loads(history)
            if isinstance(parsed, list):
                messages.extend(parsed)
        except json.JSONDecodeError:
            logger.debug("Historial de voz inválido; se ignora")
    messages.append({"role": "user", "content": transcript})

    reply = await router_llm.chat(messages, system=_system(lang))
    return VoiceResponse(transcript=transcript, reply=reply or _FALLBACK.get(lang, _FALLBACK["es"]))


def _has_gemini() -> bool:
    from app.core.config import settings

    return bool(settings.gemini_api_key)
