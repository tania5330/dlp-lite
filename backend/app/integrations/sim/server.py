"""Servidor del simulador de integraciones (LangFlow + n8n).

Ejecución:
    python -m app.integrations.sim.server        # usa SIM_PORT (por defecto 7860)
    python -m uvicorn app.integrations.sim.server:app --port 7860

Consumo: un solo proceso; la clasificación semántica NO usa LLM (motor IA en
pausa), sino el motor de patrones Regex del propio proyecto, por lo que el
consumo de RAM es mínimo.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request

from app.services.detectors.patterns import all_patterns

logger = logging.getLogger("dlp.sim")

SIM_API_KEY = os.getenv("SIM_API_KEY", "dlp-sim-key")
SIM_PORT = int(os.getenv("SIM_PORT", "7860"))

app = FastAPI(title="DLP-lite Integration Simulator", version="1.0.0")

# Estado en memoria (suficiente para pruebas; no requiere persistencia).
_state: dict[str, Any] = {"webhooks": [], "workflows": {}}


def _classify(text: str) -> list[dict[str, Any]]:
    """Clasifica el texto reutilizando el motor Regex para tipificar hallazgos."""
    findings: list[dict[str, Any]] = []
    for p in all_patterns():
        for m in p.regex.finditer(text):
            findings.append({
                "type": p.name,
                "category": p.category,
                "severity": p.severity,
                "confidence": round(float(p.confidence), 3),
                "snippet": m.group(0)[:200],
            })
    return findings


async def _safe_json(request: Request) -> Any:
    try:
        return await request.json()
    except Exception:  # noqa: BLE001
        return {"raw": (await request.body()).decode("utf-8", "ignore")}


def _require_key(key: str | None) -> None:
    if SIM_API_KEY and key != SIM_API_KEY:
        raise HTTPException(401, detail={"error": "api key inválida"})


# --------------------------------------------------------------------------- #
# Salud (el backend hace ping a /health para LangFlow y /healthz para n8n)
# --------------------------------------------------------------------------- #
@app.get("/health")
async def health_langflow() -> dict[str, str]:
    return {"status": "ok", "service": "langflow-sim"}


@app.get("/healthz")
async def health_n8n() -> dict[str, str]:
    return {"status": "ok", "service": "n8n-sim"}


# --------------------------------------------------------------------------- #
# LangFlow 1.x
# --------------------------------------------------------------------------- #
@app.post("/api/v1/run/{flow_id}")
async def run_flow(
    flow_id: str, request: Request, x_api_key: str | None = Header(default=None)
) -> dict[str, Any]:
    _require_key(x_api_key)
    body = await _safe_json(request)
    text = str(body.get("input_value") or "")[:20000]
    findings = _classify(text)
    message_text = json.dumps(
        {"flow_id": flow_id, "count": len(findings), "findings": findings},
        ensure_ascii=False,
    )
    return {
        "session_id": f"sim-{flow_id}",
        "outputs": [
            {
                "inputs": {"input_value": text},
                "outputs": [
                    {
                        "results": {
                            "message": {
                                "text": message_text,
                                "sender": "Machine",
                                "sender_name": "AI",
                            }
                        },
                        "component_display_name": "Chat Output",
                    }
                ],
            }
        ],
    }


# --------------------------------------------------------------------------- #
# n8n: webhooks
# --------------------------------------------------------------------------- #
@app.post("/webhook/{path:path}")
async def webhook(path: str, request: Request) -> dict[str, Any]:
    payload = await _safe_json(request)
    entry = {
        "path": path,
        "received_at": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }
    _state["webhooks"].append(entry)
    _state["webhooks"] = _state["webhooks"][-100:]
    logger.info("n8n-sim: webhook '%s' recibido", path)
    return {"ok": True, "workflow": path, "received_at": entry["received_at"]}


@app.get("/webhook-received")
async def webhook_received(limit: int = 20) -> dict[str, Any]:
    return {"items": _state["webhooks"][-max(1, limit):]}


# --------------------------------------------------------------------------- #
# n8n: API REST de workflows
# --------------------------------------------------------------------------- #
@app.get("/api/v1/workflows")
async def list_workflows(x_n8n_api_key: str | None = Header(default=None)) -> dict[str, Any]:
    _require_key(x_n8n_api_key)
    return {"data": list(_state["workflows"].values())}


@app.post("/api/v1/workflows", status_code=201)
async def create_workflow(
    request: Request, x_n8n_api_key: str | None = Header(default=None)
) -> dict[str, Any]:
    _require_key(x_n8n_api_key)
    body = await _safe_json(request)
    wid = str(body.get("id") or f"wf-{len(_state['workflows']) + 1}")
    workflow = {"id": wid, "name": body.get("name", wid), "active": bool(body.get("active", False))}
    _state["workflows"][wid] = workflow
    return workflow


@app.get("/api/v1/workflows/{workflow_id}")
async def get_workflow(
    workflow_id: str, x_n8n_api_key: str | None = Header(default=None)
) -> dict[str, Any]:
    _require_key(x_n8n_api_key)
    workflow = _state["workflows"].get(workflow_id)
    if workflow is None:
        raise HTTPException(404, detail={"error": "workflow no encontrado"})
    return workflow


@app.patch("/api/v1/workflows/{workflow_id}")
async def update_workflow(
    workflow_id: str, request: Request, x_n8n_api_key: str | None = Header(default=None)
) -> dict[str, Any]:
    _require_key(x_n8n_api_key)
    workflow = _state["workflows"].get(workflow_id)
    if workflow is None:
        raise HTTPException(404, detail={"error": "workflow no encontrado"})
    body = await _safe_json(request)
    for key in ("name", "active"):
        if key in body:
            workflow[key] = body[key]
    return workflow


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=SIM_PORT, log_level="info")


if __name__ == "__main__":
    main()
