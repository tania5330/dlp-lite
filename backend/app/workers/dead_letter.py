from __future__ import annotations
import json
import logging
from datetime import datetime, timezone

import redis.asyncio as redis

from app.core.config import settings

logger = logging.getLogger(__name__)


class DeadLetterQueue:
    KEY = "dlq:tasks"
    MAX_SIZE = 10_000

    def __init__(self, client: redis.Redis | None = None) -> None:
        self._r = client or redis.from_url(settings.redis_url, decode_responses=True)

    async def push(self, *, task_name: str, args: list, kwargs: dict, error: str, retries: int) -> None:
        entry = {
            "task": task_name, "args": args, "kwargs": kwargs,
            "error": error, "retries": retries,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        await self._r.lpush(self.KEY, json.dumps(entry))
        await self._r.ltrim(self.KEY, 0, self.MAX_SIZE - 1)
        logger.error("Tarea enviada a DLQ: %s | %s", task_name, error)
