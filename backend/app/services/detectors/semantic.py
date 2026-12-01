from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass

import httpx

from app.core.config import settings
from app.services.detectors.patterns import patterns_by_category, all_patterns

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SemanticHit:
    data_type: str
    category: str
    severity: str
    confidence: float
    snippet: str
    source: str


class CircuitBreaker:
    def __init__(self, fail_threshold: int = 5, reset_after: int = 60):
        self.fail_threshold = fail_threshold
        self.reset_after = reset_after
        self._fails = 0
        self._opened_at = 0.0

    def allow(self) -> bool:
        if self._fails < self.fail_threshold:
            return True
        if time.monotonic() - self._opened_at > self.reset_after:
            self._fails = 0
            return True
        return False

    def on_success(self) -> None:
        self._fails = 0

    def on_failure(self) -> None:
        self._fails += 1
        if self._fails >= self.fail_threshold:
            self._opened_at = time.monotonic()


class SemanticDetector:
    DEFAULT_THRESHOLD = 0.75

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client or httpx.AsyncClient(
            base_url=settings.langflow_url,
            timeout=settings.langflow_timeout,
            headers={"x-api-key": settings.langflow_api_key} if settings.langflow_api_key else {},
        )
        self._breaker = CircuitBreaker()

    async def classify(self, text: str, thresholds: dict[str, float] | None = None) -> list[SemanticHit]:
        thresholds = thresholds or {}
        if not self._breaker.allow():
            logger.warning("Circuit breaker abierto: fallback regex")
            return self._fallback(text)
        try:
            hits = await self._call_langflow(text)
            self._breaker.on_success()
            return [h for h in hits if h.confidence >= thresholds.get(h.data_type, self.DEFAULT_THRESHOLD)]
        except Exception as exc:
            logger.error("LangFlow falló: %s", exc)
            self._breaker.on_failure()
            return self._fallback(text)

    async def _call_langflow(self, text: str) -> list[SemanticHit]:
        payload = {"input_value": text[:20000], "output_type": "json", "input_type": "chat"}
        r = await self._client.post(f"/api/v1/run/{settings.langflow_flow_id}", json=payload)
        r.raise_for_status()
        return self._parse_response(r.json())

    @staticmethod
    def _parse_response(data: dict) -> list[SemanticHit]:
        """Extrae hallazgos tipificados de una respuesta de LangFlow.

        Soporta el sobre de LangFlow 1.x (``outputs[].outputs[].results.message``
        ``.text`` con un JSON embebido) y, por retrocompatibilidad, el formato
        plano ``outputs[].findings[]``.
        """
        out: list[SemanticHit] = []

        def _emit(items: object) -> None:
            if not isinstance(items, list):
                return
            for f in items:
                if not isinstance(f, dict):
                    continue
                out.append(SemanticHit(
                    data_type=f.get("type") or f.get("data_type") or "unknown",
                    category=f.get("category", "pii"),
                    severity=f.get("severity", "medium"),
                    confidence=float(f.get("confidence", 0.0) or 0.0),
                    snippet=(f.get("snippet") or "")[:200],
                    source="semantic",
                ))

        def _scan(node: object) -> None:
            if isinstance(node, dict):
                if "findings" in node:
                    _emit(node["findings"])
                for value in node.values():
                    _scan(value)
            elif isinstance(node, list):
                for value in node:
                    _scan(value)
            elif isinstance(node, str) and "findings" in node:
                try:
                    _scan(json.loads(node))
                except (ValueError, TypeError):
                    pass

        _scan(data)
        return out

    def _fallback(self, text: str) -> list[SemanticHit]:
        out: list[SemanticHit] = []
        for p in all_patterns():
            for m in p.regex.finditer(text):
                out.append(SemanticHit(
                    data_type=p.name, category=p.category, severity=p.severity,
                    confidence=p.confidence, snippet=m.group(0)[:200], source="regex_fallback",
                ))
        return out


async def classify_batch(texts: list[str], concurrency: int = 4) -> list[list[SemanticHit]]:
    sem = asyncio.Semaphore(concurrency)
    detector = SemanticDetector()

    async def _one(t: str):
        async with sem:
            return await detector.classify(t)

    try:
        return await asyncio.gather(*[_one(t) for t in texts])
    finally:
        await detector._client.aclose()
