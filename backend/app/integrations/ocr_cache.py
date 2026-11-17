from __future__ import annotations
import redis.asyncio as redis

from app.core.config import settings


class OCRCache:
    PREFIX = "ocr:"
    TTL = 60 * 60 * 24 * 7

    def __init__(self, client: redis.Redis | None = None) -> None:
        self._r = client or redis.from_url(settings.redis_url, decode_responses=True)

    async def get(self, file_hash: str) -> str | None:
        try:
            return await self._r.get(f"{self.PREFIX}{file_hash}")
        except Exception:
            return None

    async def set(self, file_hash: str, text: str) -> None:
        try:
            await self._r.set(f"{self.PREFIX}{file_hash}", text, ex=self.TTL)
        except Exception:
            pass
