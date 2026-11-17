from __future__ import annotations
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class VaultClient:
    @staticmethod
    async def ping_redis() -> bool:
        import redis.asyncio as redis
        r = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )
        try:
            return bool(await r.ping())
        finally:
            await r.aclose()

    @staticmethod
    async def get_secret(path: str, key: str) -> str | None:
        if not settings.vault_enabled:
            return None
        try:
            import hvac
            client = hvac.Client(url=settings.vault_addr, token=settings.vault_token)
            data = client.secrets.kv.v2.read_secret_version(path=path)
            return data["data"]["data"].get(key)
        except Exception as exc:
            logger.error("Vault falló: %s", exc)
            return None
