from __future__ import annotations

import logging

from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


async def notify_finding(notifier: NotificationService, org_id: int, path: str, findings: list[dict], severity: str, quarantined: bool) -> dict[str, bool]:
    subject = f"[DLP {severity.upper()}] {path}"
    body = (
        f"Hallazgos: {', '.join(f['data_type'] for f in findings)}\n"
        f"Ubicación: {path}\n"
        f"Acción: {'cuarentena' if quarantined else 'solo alerta'}"
    )
    return await notifier.notify(org_id, subject, body, severity)
