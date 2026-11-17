# Integraciones n8n y LangFlow — Estado y trabajo pendiente

> Documento de referencia para implementar (más adelante) las integraciones de **LangFlow** (detección semántica) y **n8n** (flujos humanos) en DLP-lite.
>
> **Contexto de arquitectura:** el núcleo del sistema (regex + remediación + reportes + auditoría) **ya funciona al 100% sin estas integraciones**. LangFlow *complementa* la detección (el regex siempre corre); n8n **no** participa en la detección, solo en flujos humanos (alertas, aprobación de remediación y reportes bajo demanda). Celery Beat sigue siendo el orquestador del cron de escaneos.

---

## 0. Diseño actual de las integraciones

### LangFlow — detección semántica (opcional)

```
scan_pipeline → SemanticDetector.classify()
             → LangFlowClient.run_flow(flow_id, texto)
             → POST {LANGFLOW_URL}/api/v1/run/{LANGFLOW_FLOW_ID}   (header x-api-key)
             → merge(regex_hits, semantic_hits)
```

- Solo se ejecuta si el flag `semantic_enabled = true`.
- Tiene *circuit breaker* (`fail_threshold=5`, `reset_after=60s`) con fallback a regex.
- Archivos: `backend/app/services/detectors/semantic.py`, `backend/app/integrations/langflow_client.py`.

### n8n — flujos humanos (topología elegida)

- **No** participa en la detección.
- Uso previsto: alertas/notificaciones, aprobación de remediación y reportes bajo demanda.
- Se integra por webhooks + API (`X-N8N-API-KEY`).
- Archivos: `backend/app/integrations/n8n_client.py`, workflows en `workflows/n8n/`.

### Puertos

| Servicio | Puerto |
|---|---|
| Backend FastAPI | 8000 |
| Frontend (Vite) | 5173 |
| PostgreSQL | 5432 |
| Redis | 6379 |
| n8n | 5678 |
| LangFlow | 7860 |

---

## 1. LangFlow — trabajo pendiente

- [ ] **L1. Corregir el parser de respuesta (bloqueante).**
  `_call_langflow()` en `backend/app/services/detectors/semantic.py` busca `outputs[].findings[]`, pero LangFlow 1.x devuelve una estructura anidada del tipo:

  ```json
  {"outputs":[{"outputs":[{"results":{"message":{"text":"..."}},"messages":[{"text":"..."}]}]}]}
  ```

  Hay que extraer el texto, aplicar `json.loads()` y mapear el `findings[]` del JSON del LLM.
  **Síntoma actual:** `semantic_hits` siempre vacío (solo funciona regex).

- [ ] **L2. Usar el UUID real del flow.**
  `/api/v1/run/{flow_id}` exige el **UUID** del flow importado, no el nombre. `LANGFLOW_FLOW_ID=classify_merged` en `backend/.env` debe ser reemplazado por el UUID real tras importar.

- [ ] **L3. Regenerar los flows como JSON importables.**
  `langflow/flows/classify_merged.json` y `explain_finding.json` son bocetos: les faltan las claves del esquema de nodo de LangFlow 1.x (`data.node.template`, `base_classes`, `output_types`, `code`, `id`, etc.).
  **Recomendado:** construirlos en la UI de LangFlow y exportarlos.

- [ ] **L4. Proveer un LLM (bloqueante).**
  `OPENAI_API_KEY` está vacío y Ollama no está instalado.
  Opciones: (a) definir una API key de OpenAI, o (b) instalar Ollama con un modelo local (`llama3.1:8b`) y apuntar `LOCAL_LLM_URL`. Sin esto el flow falla al ejecutarse.

- [ ] **L5. Definir `LANGFLOW_API_KEY`.**
  Si LangFlow corre con autenticación activa, definirla en `backend/.env`. Si `LANGFLOW_AUTO_LOGIN=true`, no aplica. Debe ser consistente entre cliente y servidor.

- [ ] **L6. Activar el flag `semantic_enabled`.**
  Está en `False` por defecto (`backend/app/core/feature_flags.py`). Activar por organización (o cambiar el default).

- [ ] **L7. Desplegar el servicio LangFlow.**
  LangFlow **requiere Python ≤ 3.13** (la máquina solo tiene 3.14) → vía Docker o venv con Python 3.12.
  En `infra/docker/docker-compose.yml`, el servicio `dlp-langflow` no tiene volumen persistente ni variables de auth.

- [ ] **L8. Alinear umbrales y taxonomía.**
  `SemanticDetector.DEFAULT_THRESHOLD = 0.75` y el mapeo de `category`/`severity` deben coincidir con lo que el flow devuelve realmente.

---

## 2. n8n — trabajo pendiente

- [ ] **N1. Ampliar `N8NClient`.**
  `backend/app/integrations/n8n_client.py` **solo tiene `ping()`**. Añadir:
  - `trigger_webhook(path, payload)`
  - `list_workflows()`
  - `create_workflow()`
  - `activate_workflow()`

  Todos con header `X-N8N-API-KEY`. Sin esto el backend no puede disparar nada.

- [ ] **N2. Añadir configuración n8n.**
  `backend/app/core/config.py` no tiene `n8n_api_key`, `n8n_webhook_url` ni un flag `n8n_enabled`. Añadirlos junto con sus variables en `.env`.

- [ ] **N3. Añadir n8n como canal de notificación.**
  `NotificationService.CHANNELS = ("email", "slack", "telegram")` en `backend/app/services/notification_service.py`.
  Añadir canal `n8n` + flag `notify_n8n` en `DEFAULTS` (`backend/app/core/feature_flags.py`) que invoque `trigger_webhook`.
  **Hoy las alertas nunca llegan a n8n.**

- [ ] **N4. Construir el flujo de aprobación de remediación (funcionalidad nueva).**
  No existe nada de aprobaciones en el backend (no hay `approval`/`pending`/`workflow` en el código).
  `RemediationAction` no tiene campo `status`.
  Requiere: (a) estado `pending_approval`, (b) endpoints `approve`/`reject` y un endpoint interno para el callback de n8n, (c) integración con `auto_quarantine`.

- [ ] **N5. Rehacer el workflow de escaneo.**
  `workflows/n8n/01_dlp_main.json` está roto y duplica el cron `*/15` de Celery Beat:
  - nodo PostgreSQL **sin credenciales**,
  - `executeCommand` a un **script inexistente**,
  - `POST /api/v1/internal/detect` **sin header `X-Internal-Token`**.

  Con la topología elegida, este workflow debe **eliminarse/rehacerse**: quitar el cron de escaneo y dejar solo notificación/aprobación.

- [ ] **N6. Hacer que el workflow de reportes genere el archivo.**
  `workflows/n8n/02_reports_async.json` solo marca `status='processing'`; nunca genera. Debe invocar `POST /api/v1/reports`.

- [ ] **N7. Revisar `/internal/detect`.**
  `backend/app/api/v1/internal.py` solo ejecuta `regex_detect()`. Si n8n debe invocar detección, el endpoint debería poder incluir LangFlow.

- [ ] **N8. (Opcional) Endpoint `/internal/due-repositories`.**
  Solo necesario si n8n orquestara el cron. **Descartado** con la topología elegida.

- [ ] **N9. Desplegar n8n y hacer el webhook alcanzable.**
  En `infra/docker/docker-compose.yml`, `dlp-n8n` no tiene variables DLP (`DLP_API_URL`, `DLP_INTERNAL_TOKEN`, `N8N_API_KEY`), ni `WEBHOOK_URL`, ni `depends_on: dlp-backend`.
  Nota: `N8N_BASIC_AUTH_*` está deprecado en versiones recientes.

- [ ] **N10. Crear credenciales dentro de n8n.**
  Credencial de PostgreSQL y credencial HTTP con header `X-Internal-Token`, usadas por los nodos.

- [ ] **N11. Exportar `N8N_API_KEY` antes de importar.**
  `scripts/import_n8n_workflows.sh` requiere `N8N_API_KEY` (se genera en la UI de n8n).

---

## 3. Infraestructura (compose + variables)

- [ ] **I1. Añadir `celery-worker` y `celery-beat`** al compose (mismo build que backend, con `command: celery -A app.workers.celery_app worker` / `beat`).
- [ ] **I2. `dlp-langflow`**: volumen persistente (`langflowdata`), `depends_on` y variables de auth.
- [ ] **I3. Unificar versión de PostgreSQL**: el compose usa `pgvector/pgvector:pg16` pero el entorno local es PostgreSQL 18.
- [ ] **I4. Añadir servicio `ollama`** si se usará LLM local (`.env.example` ya apunta a `ollama:11434`).
- [ ] **I5. Unificar variables entre entornos**: `LANGFLOW_URL`, `LOCAL_LLM_URL`, `POSTGRES_USER` difieren entre `backend/.env` y `.env.example`.
- [ ] **I6. Añadir healthchecks y `depends_on`** para n8n y langflow.

---

## 4. Requisitos externos del entorno

1. **Docker con WSL 2** — falta el kernel (`wsl --update` requiere permisos de administrador). Es la vía limpia para levantar n8n + LangFlow + Redis juntos.
2. **Alternativa sin Docker** — Python **3.12** (para LangFlow), **Redis nativo Windows** (Memurai) y n8n vía npm.
3. **LLM** — API key de OpenAI **o** Ollama con modelo local.
4. **Redis estable** — hoy solo corre en WSL y se apaga al detenerse la VM.

---

## 5. Orden recomendado de implementación

1. **Infra primero:** `celery-worker`/`celery-beat` en el compose + variables `N8N_*` / `LANGFLOW_*`. *(I1–I6)*
2. **LangFlow:** importar flow real → obtener UUID → corregir el parser → configurar LLM → activar `semantic_enabled`. *(L1–L8)*
3. **n8n base:** `n8n_api_key` en config + `.env` → ampliar `N8NClient`. *(N1–N2)*
4. **Notificaciones:** canal `n8n` en `NotificationService` + flag `notify_n8n`. *(N3)*
5. **Aprobación de remediación:** estado + endpoints + callback *(funcionalidad nueva)*. *(N4)*
6. **Rehacer workflows:** quitar el cron duplicado; dejar notificación + aprobación + reportes reales. *(N5–N6)*
7. **Importar y verificar:** `scripts/import_n8n_workflows.sh` / `import_langflow.sh` y validar con `GET /api/v1/health/ready`.

---

## 6. Estado verificado al documentar

| Servicio | Estado |
|---|---|
| PostgreSQL | OK (`true`) |
| Backend FastAPI (8000) | arriba |
| Frontend Vite | arriba |
| Celery worker + beat | lanzados |
| Redis | no estable (solo WSL) |
| n8n | no instalado |
| LangFlow | no instalado |

**Health check:** `GET /api/v1/health/ready` → `postgres` es el único requisito bloqueante; `redis`, `n8n` y `langflow` degradan el estado a `degraded` pero no impiden la operación.

**Nota IPv6:** `localhost` resuelve primero a `::1`; el Redis de WSL solo escucha en IPv4. Por eso `backend/.env` usa `REDIS_URL=redis://127.0.0.1:6379/0`.
