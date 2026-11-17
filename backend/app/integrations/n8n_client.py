from __future__ import annotations
import httpx


class N8NClient:
    def __init__(self, base_url: str = "http://localhost:5678") -> None:
        self.base = base_url

    async def ping(self) -> bool:
        async with httpx.AsyncClient(timeout=5) as c:
            try:
                r = await c.get(f"{self.base}/healthz")
                return r.status_code < 400
            except Exception:
                return False
