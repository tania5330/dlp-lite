from __future__ import annotations

import logging
import time
from collections import defaultdict

import httpx

from app.core.config import settings
from app.core.feature_flags import FeatureFlagService
from app.integrations.n8n_client import N8NClient

logger = logging.getLogger(__name__)


class NotificationService:
    CHANNELS = ("email", "slack", "telegram", "n8n")
    RATE_WINDOW = 60
    RATE_MAX = 30

    def __init__(self, flags: FeatureFlagService) -> None:
        self.flags = flags
        self._hits: dict[str, list[float]] = defaultdict(list)

    def _allow(self, channel: str) -> bool:
        now = time.monotonic()
        bucket = self._hits[channel]
        self._hits[channel] = [t for t in bucket if now - t < self.RATE_WINDOW]
        if len(self._hits[channel]) >= self.RATE_MAX:
            logger.warning("Rate limit alcanzado en canal %s", channel)
            return False
        self._hits[channel].append(now)
        return True

    async def notify(self, org_id: int, subject: str, body: str, severity: str) -> dict[str, bool]:
        results: dict[str, bool] = {}
        for channel in self.CHANNELS:
            flag_key = f"notify_{channel}"
            try:
                enabled = await self.flags.is_enabled(org_id, flag_key)
            except Exception:
                enabled = False
            if not enabled or not self._allow(channel):
                results[channel] = False
                continue
            try:
                results[channel] = await self._send(channel, subject, body, severity)
            except Exception as exc:
                logger.error("Fallo notificación %s: %s", channel, exc)
                results[channel] = False
        return results

    async def _send(self, channel: str, subject: str, body: str, severity: str) -> bool:
        if channel == "slack" and settings.slack_webhook_url:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(settings.slack_webhook_url, json={"text": f"*[{severity.upper()}]* {subject}\n{body}"})
                return r.status_code < 300
        if channel == "telegram" and settings.telegram_bot_token and settings.telegram_chat_id:
            url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(url, json={"chat_id": settings.telegram_chat_id, "text": f"[{severity.upper()}] {subject}\n{body}"})
                return r.status_code < 300
        if channel == "email":
            logger.info("Email a %s: %s", settings.alert_email_to, subject)
            return True
        if channel == "n8n":
            if not settings.n8n_enabled:
                return False
            return await N8NClient().trigger_webhook(
                "dlp-alert", {"subject": subject, "body": body, "severity": severity}
            )
        return False
