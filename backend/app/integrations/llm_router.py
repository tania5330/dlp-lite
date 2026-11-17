from __future__ import annotations
import logging
from enum import Enum

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    OPENAI = "openai"
    LOCAL = "local"
    DISABLED = "disabled"


class LLMRouter:
    def __init__(self) -> None:
        self.primary = LLMProvider(settings.llm_primary)
        self.fallback = LLMProvider(settings.llm_fallback)

    async def complete(self, prompt: str, *, system: str | None = None) -> str | None:
        for provider in (self.primary, self.fallback, LLMProvider.DISABLED):
            if provider == LLMProvider.DISABLED:
                return None
            try:
                return await self._call(provider, prompt, system)
            except Exception as exc:
                logger.warning("LLM %s falló: %s", provider, exc)
        return None

    async def _call(self, provider: LLMProvider, prompt: str, system: str | None) -> str:
        if provider == LLMProvider.OPENAI:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": settings.openai_model,
                        "messages": [*([{"role": "system", "content": system}] if system else []),
                                     {"role": "user", "content": prompt}],
                        "temperature": 0.0,
                    },
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        if provider == LLMProvider.LOCAL:
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(
                    f"{settings.local_llm_url}/api/generate",
                    json={"model": settings.local_llm_model, "prompt": prompt, "stream": False},
                )
                r.raise_for_status()
                return r.json().get("response", "")
        raise RuntimeError(f"Proveedor no soportado: {provider}")
