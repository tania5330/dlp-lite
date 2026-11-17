from __future__ import annotations
import httpx

from app.core.config import settings


class LangFlowClient:
    def __init__(self) -> None:
        self.base = settings.langflow_url
        self.headers = {"x-api-key": settings.langflow_api_key} if settings.langflow_api_key else {}

    async def ping(self) -> bool:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{self.base}/health", headers=self.headers)
            return r.status_code < 400

    async def run_flow(self, flow_id: str, text: str) -> dict:
        async with httpx.AsyncClient(timeout=settings.langflow_timeout) as c:
            r = await c.post(
                f"{self.base}/api/v1/run/{flow_id}",
                headers=self.headers,
                json={"input_value": text[:20000], "output_type": "json", "input_type": "chat"},
            )
            r.raise_for_status()
            return r.json()
