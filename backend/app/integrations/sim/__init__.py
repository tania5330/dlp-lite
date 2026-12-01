"""Simulador ligero y compatible de LangFlow y n8n para DLP-lite.

Este paquete permite ejercitar las integraciones del backend sin instalar las
herramientas reales (pesadas en disco y RAM). Un único proceso FastAPI expone
los contratos que el backend espera:

* LangFlow 1.x: ``POST /api/v1/run/{flow_id}`` (cabecera ``x-api-key``).
* n8n:         webhooks (``POST /webhook/{path}``) y API REST
  (``X-N8N-API-KEY``) para gestionar workflows.
"""
