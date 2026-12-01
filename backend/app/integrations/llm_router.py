from __future__ import annotations
import base64
import logging
from enum import Enum

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    OPENAI = "openai"
    GEMINI = "gemini"
    LOCAL = "local"
    DISABLED = "disabled"


ChatMessage = dict  # {"role": "user" | "assistant", "content": str}

_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class LLMRouter:
    def __init__(self) -> None:
        self.primary = LLMProvider(settings.llm_primary)
        self.fallback = LLMProvider(settings.llm_fallback)

    def _provider_order(self, preferred: str | None) -> list[LLMProvider]:
        order: list[str | None] = [preferred] if preferred else []
        # Gemini tiene prioridad cuando la clave está configurada.
        if settings.gemini_api_key:
            order.append(LLMProvider.GEMINI.value)
        order += [self.primary.value, self.fallback.value, LLMProvider.DISABLED.value]
        seen: set[str] = set()
        resolved: list[LLMProvider] = []
        for name in order:
            if not name or name in seen:
                continue
            seen.add(name)
            try:
                resolved.append(LLMProvider(name))
            except ValueError:
                logger.warning("Proveedor LLM desconocido: %s", name)
        return resolved

    async def complete(self, prompt: str, *, system: str | None = None) -> str | None:
        return await self.chat([{"role": "user", "content": prompt}], system=system)

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        system: str | None = None,
        provider: str | None = None,
    ) -> str | None:
        for candidate in self._provider_order(provider):
            if candidate == LLMProvider.DISABLED:
                return None
            try:
                return await self._call(candidate, messages, system)
            except Exception as exc:
                logger.warning("LLM %s falló: %s", candidate, exc)
        return None

    async def _call(self, provider: LLMProvider, messages: list[ChatMessage], system: str | None) -> str:
        if provider == LLMProvider.OPENAI:
            return await self._openai(messages, system)
        if provider == LLMProvider.GEMINI:
            return await self._gemini(messages, system)
        if provider == LLMProvider.LOCAL:
            return await self._local(messages)
        raise RuntimeError(f"Proveedor no soportado: {provider}")

    async def _openai(self, messages: list[ChatMessage], system: str | None) -> str:
        payload = {
            "model": settings.openai_model,
            "messages": [
                *([{"role": "system", "content": system}] if system else []),
                *messages,
            ],
            "temperature": 0.0,
        }
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    async def _gemini(self, messages: list[ChatMessage], system: str | None) -> str:
        contents = [
            {
                "role": "model" if m.get("role") == "assistant" else "user",
                "parts": [{"text": m.get("content", "")}],
            }
            for m in messages
        ]
        payload: dict = {
            "contents": contents,
            "generationConfig": {"temperature": 0.2},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        data = await self._gemini_request(payload, timeout=60)
        return data["candidates"][0]["content"]["parts"][0]["text"]

    async def _local(self, messages: list[ChatMessage]) -> str:
        prompt = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in messages)
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post(
                f"{settings.local_llm_url}/api/generate",
                json={"model": settings.local_llm_model, "prompt": prompt, "stream": False},
            )
            r.raise_for_status()
            return r.json().get("response", "")

    async def _gemini_request(self, payload: dict, *, timeout: int) -> dict:
        url = f"{_GEMINI_BASE}/{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(url, json=payload)
            r.raise_for_status()
            return r.json()

    async def transcribe(self, audio: bytes, mime_type: str = "audio/webm") -> str | None:
        """Transcribe audio usando Gemini (comprende el audio de forma nativa)."""
        if not settings.gemini_api_key:
            return None
        encoded = base64.b64encode(audio).decode("ascii")
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                "Transcribe el siguiente audio a texto en el mismo idioma "
                                "en que se habla. Devuelve únicamente la transcripción, sin "
                                "comentarios ni formato adicional."
                            )
                        },
                        {"inline_data": {"mime_type": mime_type, "data": encoded}},
                    ],
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }
        data = await self._gemini_request(payload, timeout=120)
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (KeyError, IndexError):
            return None
