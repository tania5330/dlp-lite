# Despliegue de DLP-lite

Guía de verificación local y despliegue en la nube del stack DLP-lite.

## 1. Arquitectura de despliegue

```
┌──────────────┐     HTTPS      ┌──────────────────────────────┐
│   Frontend   │ ─────────────► │  Backend FastAPI (Render)    │
│  (Vercel)    │   VITE_API_URL │  · REST /api/v1             │
│  React+Vite  │                │  · Auditoría tamper-evident  │
└──────┬───────┘                └───────┬──────────┬──────────┘
       │                                │          │
       │                                │          │ SQL/asyncpg
       │                       ┌────────▼──────┐  ┌▼──────────────┐
       │                       │ Redis (Render)│  │ PostgreSQL 16 │
       │                       │ (Celery)      │  │ (pgvector opt)│
       │                       └───────────────┘  └───────────────┘
       │
       │                       ┌──────────────────────────────┐
       └── opcional ──────────► │ Motor de IA (Render, Docker) │
                                │  Streamlit :8501 ($PORT)     │
                                │  FastAPI /detect :8502       │
                                └──────────────────────────────┘
```

| Componente | Carpeta | Plataforma sugerida | Artefacto |
|---|---|---|---|
| Frontend (React/Vite) | `frontend/` | Vercel | `frontend/vercel.json` |
| Backend (FastAPI) | `backend/` | Render (Docker) | `backend/Dockerfile` |
| Worker (Celery) | `backend/` | Render (worker, Docker) | `backend/Dockerfile` |
| PostgreSQL + Redis | — | Render (gestionados) | `render.yaml` |
| Motor de IA (Streamlit) | `motor_ia/` | Render (Docker) | `motor_ia/Dockerfile` |

---

## 2. Verificación local

### 2.1 Frontend

```powershell
cd dlp-lite\frontend
npm ci            # instala dependencias desde package-lock.json
npm run build     # tsc -b && vite build  → genera dist/
npm run dev       # servidor de desarrollo en http://localhost:5173
```

- El build debe terminar sin errores de TypeScript.
- El dev server usa un proxy de Vite: `/api/*` → `http://127.0.0.1:8000` (ver `vite.config.ts`).
- Rutas SPA gestionadas con `react-router-dom` en `src/router/routes.tsx`
  (`/login`, `/`, `/findings`, `/files`, `/remediation`, `/reports`, `/audit`,
  `/repositories`, `/users`, `/403`, `*`).

### 2.2 Backend

```powershell
cd dlp-lite\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head                                  # migraciones (rol admin)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Documentación interactiva: `http://127.0.0.1:8000/api/docs`
- Readiness probe: `GET /api/v1/health/ready` (requiere PostgreSQL; Redis/n8n/LangFlow/OCR/SMB son opcionales).

### 2.3 Motor de IA

```powershell
cd dlp-lite\motor_ia
.\.venv\Scripts\Activate.ps1
streamlit run app.py --server.port 8501        # interfaz (8501)
uvicorn api.main:app --host 0.0.0.0 --port 8502 # API interno /detect (8502)
```

- Comprobación rápida de imports y endpoints:
  `/models`, `/detect`, `/health` en `http://127.0.0.1:8502`.
- Para un único proceso, exportar `MOTOR_IA_EMBED_API=1` (el API corre en un hilo).

---

## 3. Despliegue en producción

### 3.1 Backend + Worker + PostgreSQL + Redis (Render)

1. Sube el repositorio a GitHub (raíz = carpeta `dlp-lite`).
2. En Render: **New → Blueprint**, selecciona el repo. Render leerá `render.yaml`.
3. Completa las variables marcadas con `sync: false`:
   - `DLP_DOMAIN`, `DLP_ORIGIN` (URL del frontend en Vercel), `DLP_ADMIN_EMAIL`,
     `DLP_ADMIN_PASSWORD`, `GEMINI_API_KEY`, `LANGFLOW_URL`, `N8N_URL`.
   - El worker y el motor IA **no requieren copiar nada**: `JWT_SECRET`,
     `JWT_REFRESH_SECRET` y `DLP_INTERNAL_TOKEN` se generan **una sola vez** en el
     Environment Group `dlp-secrets` (definido en `render.yaml`) y Render los inyecta
     automáticamente en backend, worker y motor IA.
4. Tras el primer deploy, aplica las migraciones. Opción A (Job de Render) o
   opción B (SSH/Shell del servicio backend):

   ```bash
   alembic upgrade head
   ```

> **pgvector:** la migración `0001_initial_schema.py` crea la extensión `vector`
> solo si está disponible (`pg_available_extensions`); si no, degrada sin error.

### 3.2 Frontend (Vercel)

1. En Vercel: **Add New → Project**, importa el repositorio.
2. **Root Directory:** `dlp-lite/frontend` (monorepo). Vercel detecta `vercel.json`.
3. **Environment Variables:** define `VITE_API_URL` con la URL pública del backend:

   ```
   VITE_API_URL = https://dlp-backend.onrender.com/api/v1
   ```

4. Deploy. `vercel.json` fuerza el fallback SPA (`/(.*) → /index.html`) para que
   las rutas de React Router funcionen al recargar.
5. **CORS:** el valor `DLP_ORIGIN` del backend debe ser exactamente el dominio del
   frontend (p. ej. `https://dlp-lite.vercel.app`) para habilitar `withCredentials`.

### 3.3 Motor de IA (Render)

- El servicio `dlp-motor-ia` expone el Streamlit en `$PORT` (8501, público) y el API
  interno `/detect` en 8502 **dentro del contenedor**.
- Configura `DLP_BACKEND_URL`, `N8N_WEBHOOK_BASE` y `LANGFLOW_URL`. El token interno
  llega por el Environment Group `dlp-secrets` y se lee como `DLP_INTERNAL_TOKEN`
  (el código acepta también `INTERNAL_TOKEN` como fallback).

**Acceso del backend a `/detect` (puerto 8502).** Render enruta solo un puerto
público por web service (`$PORT`), pero los servicios de la misma cuenta y región
comparten una **red privada**, y un web service puede escuchar en puertos
adicionales para tráfico privado. Por tanto el backend puede llamar a
`http://<host-interno-del-motor-ia>:8502/detect` sin salir a internet. El host
interno se obtiene en el panel de Render del servicio (**Connect → Internal**).

**Resultados, tablas y gráficos: precargados sin disco persistente.** Todo el
contenido por defecto del motor IA viaja **dentro de la imagen**, no en un volumen:

- **Tablas, números y gráficos interactivos:** los JSON de `results/` y `artifacts/`
  están versionados en git y se hornean en la imagen; las pestañas los leen con
  `@st.cache_data` y las figuras Plotly se reconstruyen **en memoria**
  (`pipeline/interactive.py`), sin PNG ni disco.
- **Figuras PNG 600 ppp y `selection_report.md`:** se regeneran **durante el build**
  con `RUN python populate_streamlit.py`, a partir de esos mismos JSON (por eso los PNG
  siguen en `.gitignore`/`.dockerignore` y no hace falta versionarlos).
- **Pesos del modelo (`production_model/model.safetensors`, ~417 MB):** se versionan
  con **Git LFS** (ver `.gitattributes`) y se hornean en la imagen. Render descarga los
  objetos LFS durante el `git clone` del build, de modo que el modelo queda dentro de la
  imagen y **no requiere disco persistente**.

  ```bash
  # Alta inicial del peso en Git LFS (una sola vez, desde la raíz del repo):
  git lfs install
  git lfs track "motor_ia/production_model/*.safetensors"
  git add .gitattributes .gitignore motor_ia/production_model/model.safetensors
  git commit -m "chore(motor_ia): versionar pesos de producción vía Git LFS"
  git push origin main
  ```

- Gracias a esto, `dlp-motor-ia` corre en **plan `free`** (sin el bloque `disk:`),
  igual que el resto de servicios.

### 3.4 Alternativa local con Docker Compose

```powershell
cd dlp-lite\infra\docker
docker compose --env-file ../../.env up --build
```

| Servicio | URL local |
|---|---|
| Frontend (nginx) | http://localhost:3000 |
| Backend (FastAPI) | http://localhost:8000 |
| n8n | http://localhost:5678 |
| LangFlow | http://localhost:7860 |
| PostgreSQL | localhost:5432 |
| Redis | localhost:6379 |

---

## 4. Variables de entorno

Referencia completa en [.env.example](file:///c:/SOFTWARE/SEGURIDAD/dlp-lite/.env.example).

| Variable | Componente | Descripción |
|---|---|---|
| `VITE_API_URL` | Frontend | URL base del backend (incluye `/api/v1`). |
| `DLP_ORIGIN` | Backend | Origen permitido por CORS (dominio del frontend). |
| `POSTGRES_*` | Backend/Worker | Conexión PostgreSQL. |
| `REDIS_URL` | Backend/Worker | Requerido por Celery. |
| `JWT_SECRET` / `JWT_REFRESH_SECRET` | Backend/Worker | Firma de tokens; mismo valor vía Environment Group `dlp-secrets`. |
| `DLP_INTERNAL_TOKEN` | Backend/Motor IA | Autentica hallazgos internos; mismo valor vía `dlp-secrets`. |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Backend | Chatbot y transcripción de voz (`gemini-2.5-flash`). |
| `DLP_BACKEND_URL` | Motor IA | URL del backend para publicar hallazgos. |
| `ACTIVE_MODEL` | Motor IA | Modelo activo (`OpenMed` por defecto). |

---

## 5. Limitaciones y mejoras futuras

**Limitaciones actuales**

- **Pesos del modelo vía Git LFS:** los pesos (`*.safetensors`, ~417 MB) superan el
  límite de 100 MB por archivo de GitHub, así que se versionan con **Git LFS**
  (`.gitattributes`) y se hornean en la imagen; Render descarga los objetos LFS en el
  build. Requiere `git lfs` instalado al subir el repo y consume cuota de LFS.
- **Sin disco persistente:** el despliegue es gratuito (plan `free`). Toda la precarga
  (JSON, figuras PNG, pesos) vive en la imagen; el contenedor es efímero y se
  reconstruye/reinicia sin perder nada.
- **Carga perezosa del modelo:** el motor IA **no** carga los pesos al arrancar; las
  pestañas de resultados (EDA…Reportes) leen los JSON precargados. El modelo se carga al
  primer uso de la pestaña Inferencia (o `/detect`), una sola vez por proceso. Por eso el
  dashboard arranca en 512 MB (free/Starter); si la inferencia diera OOM, subir a
  **Standard (2 GB, ~$25/mo)** — free y Starter comparten 512 MB.

> Alternativa sin LFS: alojar los pesos en un bucket (S3/GCS) y descargarlos al arrancar
> el contenedor a un FS efímero (no persistente), con `curl` en un step del Dockerfile.
- **Motor IA y red privada:** el `/detect` (8502) no es público, pero es alcanzable
  por otros servicios de la misma cuenta y región vía red privada (disponible también
  en el plan free). Si el backend y el motor IA quedan en regiones distintas, no hay
  conectividad interna y habría que exponer el API en `$PORT`.
- **Imagen del motor IA pesada:** incluye PyTorch (variante CPU) y `transformers`;
  el tamaño de imagen supera el de los otros servicios.
- **Redis/n8n/LangFlow opcionales:** degradan funcionalidad asíncrona y de análisis
  semántico, pero no bloquean el arranque (`/health/ready` los reporta como `false`).
- **Simuladores locales:** `backend/app/integrations/sim/server.py` emula n8n/LangFlow;
  no sustituye a los servicios reales en producción.

**Mejoras futuras**

- Almacenar los pesos del modelo en un bucket (S3/GCS) o en un disco de Render y
  descargarlos al arrancar el contenedor.
- Code-splitting del bundle del frontend (Vite advierte de un chunk > 500 kB).
- Migrar las migraciones a un Job dedicado de Render en el pipeline de despliegue.
- Endurecer el rol de PostgreSQL (`dlp_app`) y usar un gestor de secretos (Vault) en producción.
