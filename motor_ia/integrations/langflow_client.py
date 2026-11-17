"""Cliente de integración con **LangFlow** (REQUISITO del proyecto).

Rol de LangFlow en la arquitectura
----------------------------------
LangFlow es la **capa de examen semántico**: recibe el texto ya extraído y determina,
mediante un *flow* con LLM, si contiene información sensible. Devuelve hallazgos
tipificados que se fusionan con los del motor Regex del backend.

Flow requerido en LangFlow
--------------------------
Un flow (``LANGFLOW_FLOW_ID``) con esta topología:

    [Chat Input] -> [Prompt / Plantilla de clasificación PII] -> [LLM (OpenAI u Ollama)]
                 -> [Parser de salida] -> [Chat Output]

El prompt debe exigir **JSON estricto** con esta forma (una lista de hallazgos):

    {"findings": [
        {"type": "national_id", "category": "pii",
         "severity": "high", "confidence": 0.93, "snippet": "12345678Z"}
    ]}

Recomendación: exponer el modelo fine-tuneado del motor de IA como nodo (Custom Component /
API) o, en su defecto, instruir al LLM con la taxonomía de ``detector_service.ENTITY_MAP``.

Parser de la respuesta (clave)
------------------------------
LangFlow 1.x **no** devuelve un array plano ``outputs[].findings[]``; devuelve una
estructura anidada del tipo::

    {"outputs": [{"outputs": [{"results": {"message": {"text": "{...json...}"}},
                               "messages": [{"text": "{...json...}"}]}]}]}

Este cliente extrae el texto de forma recursiva, le aplica ``json.loads`` (tolerando
bloques markdown ```json) y mapea ``findings[]`` al esquema de DLP-lite.

Resiliencia
-----------
Circuit breaker: 3 fallos consecutivos → apertura 60 s → ``LangFlowUnavailable``.
El llamador (``inference.py`` / ``api/main.py``) debe entonces usar el **modelo local**
de ``detector_service`` como *fallback*.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Iterator

import httpx

from config import settings
from detector_service import Finding
from integrations.resilience import CircuitBreaker, run_sync

logger = logging.getLogger(__name__)


class LangFlowUnavailable(RuntimeError):
    """Indica que LangFlow no está disponible y debe usarse el modelo local."""


# --------------------------------------------------------------------------- parser
def _iter_texts(node: Any) -> Iterator[str]:
    """Recorre recursivamente cualquier estructura de LangFlow y produce textos."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        # Salidas canónicas conocidas primero.
        for key in ("text", "message", "result", "results", "messages", "outputs", "content"):
            if key in node:
                yield from _iter_texts(node[key])
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from _iter_texts(item)


def _first_json_payload(raw: str) -> Any:
    """Extrae el primer objeto/array JSON válido contenido en ``raw``."""
    text = raw.strip()
    # Quita fences markdown ```json ... ```
    fence = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Busca el primer '{' o '[' y prueba a decodificar desde ahí.
    for match in re.finditer(r"[\{\[]", text):
        candidate = text[match.start():]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None


def _map_items(items: Any) -> list[Finding]:
    """Mapea una lista de dicts de hallazgos al esquema de DLP-lite."""
    findings: list[Finding] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        findings.append(
            Finding(
                data_type=item.get("type") or item.get("data_type") or "unknown",
                category=item.get("category", "pii"),
                severity=item.get("severity", "medium"),
                snippet=(item.get("snippet") or "")[:200],
                confidence=float(item.get("confidence", 0.0)),
                source="langflow",
            )
        )
    return findings


def parse_findings(data: dict) -> list[Finding]:
    """Convierte la respuesta cruda de LangFlow en hallazgos normalizados.

    Soporta dos variantes:
    1. Estructura **anidada de LangFlow 1.x** (``outputs[].outputs[].results.message.text``),
       donde el JSON de hallazgos viaja como texto.
    2. Estructura **plana** (``outputs[].findings[]``), por robustez/compatibilidad.
    """
    # Variante 1: texto anidado con JSON embebido.
    for raw in _iter_texts(data.get("outputs", data)):
        if not raw or "{" not in raw:
            continue
        payload = _first_json_payload(raw)
        if payload is None:
            continue
        items = payload.get("findings", []) if isinstance(payload, dict) else payload
        findings = _map_items(items)
        if findings:
            return findings

    # Variante 2: lista plana de hallazgos ya estructurada.
    for out in data.get("outputs", []) or []:
        if isinstance(out, dict) and isinstance(out.get("findings"), list):
            findings = _map_items(out["findings"])
            if findings:
                return findings
    return []


class LangFlowClient:
    """Cliente del *examen semántico* de LangFlow."""

    def __init__(self) -> None:
        self.base = settings.langflow_url.rstrip("/")
        self._breaker = CircuitBreaker(settings.breaker_fail_threshold, settings.breaker_reset_after, name="langflow")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if settings.langflow_api_key:
            headers["x-api-key"] = settings.langflow_api_key
        return headers

    async def run_flow(self, text: str) -> list[Finding]:
        """Ejecuta el flow de examen semántico sobre ``text``.

        Lanza ``LangFlowUnavailable`` si el circuito está abierto o si la llamada falla,
        para que el llamador aplique el *fallback* al modelo local.
        """
        if not self._breaker.allow():
            raise LangFlowUnavailable("circuit_open")
        url = f"{self.base}/api/v1/run/{settings.langflow_flow_id}"
        payload = {"input_value": text[:20000], "output_type": "text", "input_type": "chat"}
        try:
            async with httpx.AsyncClient(timeout=settings.langflow_timeout) as client:
                response = await client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                data = response.json()
            self._breaker.on_success()
            return parse_findings(data)
        except Exception as exc:  # noqa: BLE001
            self._breaker.on_failure()
            logger.error("LangFlow: fallo en run_flow (%s): %s", url, exc)
            raise LangFlowUnavailable(f"{type(exc).__name__}: {exc}") from exc

    async def ping(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base}/health", headers=self._headers())
                return response.status_code < 400
        except Exception:  # noqa: BLE001
            return False

    # --------------------------------------------------- API síncrona (Streamlit)
    def run_flow_sync(self, text: str) -> list[Finding]:
        return run_sync(self.run_flow(text))

    def ping_sync(self) -> bool:
        return run_sync(self.ping())

    @property
    def is_open(self) -> bool:
        return self._breaker.is_open
