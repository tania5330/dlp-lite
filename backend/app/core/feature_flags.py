from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feature_flag import FeatureFlag

DEFAULTS: dict[str, dict[str, Any]] = {
    "phase_f_enabled": {"default": True, "description": "MVP: escaneo básico + regex"},
    "phase_l_enabled": {"default": False, "description": "Incremental + semántica + OCR"},
    "phase_d_enabled": {"default": False, "description": "Multi-org + tuning FP + hardening"},
    "ocr_enabled": {"default": False, "description": "OCR Tesseract en PDFs"},
    "semantic_enabled": {"default": False, "description": "Clasificación LangFlow"},
    "auto_quarantine": {"default": False, "description": "Mover a cuarentena sin confirmación"},
    "notify_email": {"default": True, "description": "Notificar por email"},
    "notify_slack": {"default": False, "description": "Notificar por Slack"},
    "notify_telegram": {"default": False, "description": "Notificar por Telegram"},
    "notify_n8n": {"default": False, "description": "Disparar flujos de n8n (alertas/resúmenes)"},
    "false_positive_learning": {"default": False, "description": "Aprendizaje de FP"},
}


@dataclass(slots=True)
class FlagValue:
    key: str
    value: Any
    description: str


class FeatureFlagService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, org_id: int, key: str) -> Any:
        if key not in DEFAULTS:
            raise KeyError(f"Flag desconocido: {key}")
        row = (await self.db.execute(
            select(FeatureFlag).where(
                FeatureFlag.organization_id == org_id, FeatureFlag.key == key
            )
        )).scalar_one_or_none()
        return row.value if row is not None else DEFAULTS[key]["default"]

    async def is_enabled(self, org_id: int, key: str) -> bool:
        return bool(await self.get(org_id, key))

    async def set(self, org_id: int, key: str, value: Any, actor_id: int) -> FlagValue:
        if key not in DEFAULTS:
            raise KeyError(f"Flag desconocido: {key}")
        row = (await self.db.execute(
            select(FeatureFlag).where(
                FeatureFlag.organization_id == org_id, FeatureFlag.key == key
            )
        )).scalar_one_or_none()
        if row is None:
            row = FeatureFlag(
                organization_id=org_id, key=key, value=value,
                description=DEFAULTS[key]["description"], updated_by=actor_id,
            )
            self.db.add(row)
        else:
            row.value = value
            row.updated_by = actor_id
        await self.db.flush()
        return FlagValue(key=key, value=value, description=row.description)

    async def all_for_org(self, org_id: int) -> dict[str, FlagValue]:
        rows = {
            r.key: r for r in (await self.db.execute(
                select(FeatureFlag).where(FeatureFlag.organization_id == org_id)
            )).scalars()
        }
        out: dict[str, FlagValue] = {}
        for key, meta in DEFAULTS.items():
            if key in rows:
                out[key] = FlagValue(key, rows[key].value, rows[key].description)
            else:
                out[key] = FlagValue(key, meta["default"], meta["description"])
        return out
