# Motor de IA de DLP-lite
# ---------------------------------------------------------------------------
# Expone dos procesos en un mismo contenedor:
#   - Streamlit (interfaz humana)        -> $PORT (por defecto 8501)
#   - FastAPI interno /detect (backend)  -> 8502
#
# PRECARGA SIN DISCO PERSISTENTE — todo el contenido por defecto vive en la imagen:
#   - Los pesos de production_model/*.safetensors se versionan con Git LFS (ver
#     .gitattributes) y se hornean aquí; Render descarga los objetos LFS en el build.
#   - Las figuras PNG 600 ppp, selection_report.md y el puente artifacts/ se regeneran
#     en el build con `populate_streamlit.py`, a partir de los JSON de results/ (que sí
#     están versionados). No se necesita ningún volumen persistente.
#   - Si faltaran los pesos, el servicio degrada al fallback heurístico (no rompe).
# ---------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8501 \
    FASTMODEL_DIR=/app/production_model \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Dependencias de sistema: OCR (poppler/pdftotext) y librerías nativas de torch.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl poppler-utils libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# PyTorch en variante CPU (imagen mucho más ligera; no requiere GPU para la demo).
# Se instala primero para que el resto de requirements lo encuentre ya satisfecho.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install -r requirements.txt

COPY . .

# Precarga los artefactos derivados (figuras PNG 600 ppp, selection_report.md y el
# puente artifacts/) desde los JSON versionados de results/. Lee datos reales; no
# entrena ni evalúa. Deja el dashboard completo listo sin disco persistente.
RUN python populate_streamlit.py

EXPOSE 8501 8502

# Arranca el API interno en segundo plano y Streamlit en primer plano ($PORT).
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port 8502 & exec streamlit run app.py --server.port ${PORT:-8501} --server.address 0.0.0.0"]
