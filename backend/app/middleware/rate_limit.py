from __future__ import annotations
import time

import redis.asyncio as redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 120, window_seconds: int = 60):
        super().__init__(app)
        self.max = max_requests
        self.window = window_seconds
        self._r: redis.Redis | None = None
        self._redis_available: bool = True
        self._last_failed: float = 0

    async def _redis(self) -> redis.Redis | None:
        now = time.monotonic()
        if not self._redis_available and (now - self._last_failed < 30):
            return None
        if self._r is None:
            self._r = redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )
        return self._r

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith(("/health", "/docs", "/openapi", "/api/docs")):
            return await call_next(request)
        try:
            r = await self._redis()
            if r is not None:
                ip = request.client.host if request.client else "unknown"
                key = f"rl:{ip}"
                now = time.time()
                pipe = r.pipeline()
                pipe.zremrangebyscore(key, 0, now - self.window)
                pipe.zadd(key, {str(now): now})
                pipe.zcard(key)
                pipe.expire(key, self.window)
                _, _, count, _ = await pipe.execute()
                self._redis_available = True
                if count > self.max:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Demasiadas peticiones", "retry_after": self.window},
                        headers={"Retry-After": str(self.window)},
                    )
        except Exception:
            self._redis_available = False
            self._last_failed = time.monotonic()
        return await call_next(request)
