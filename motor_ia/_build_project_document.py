# -*- coding: utf-8 -*-
"""Documento técnico integral de DLP-lite — centrado en el SISTEMA.

El sistema DLP-lite detecta datos vulnerables (PII, credenciales, financieros)
en las carpetas de una empresa. El motor de IA entrena y evalúa modelos y
selecciona el mejor, que alimenta la detección del sistema.

Fuentes de datos (todas reales; nada inventado):
  - backend/app/**                      (arquitectura, patrones, pipeline, taxonomía)
  - demo-data/** + backend/scripts/seed_demo.py
  - motor_ia/results/*.json|*.csv       (motor de IA)
  - motor_ia/results/plots/*.png        (figuras del motor IA a 600 DPI)
  - ../jmeter/sweep_summary_*.csv, ../jmeter/reports/*/statistics.json

Las tablas y figuras del motor de IA (sección 5) se obtienen llamando a
``pipeline.report_builder.build_blocks()``, de modo que se reutiliza el MISMO
contenido exportable a Excel/Word/PDF del motor, con su interpretación (azul)
y explicabilidad (amarillo).

Salida: c:\\SOFTWARE\\SEGURIDAD\\Documento_Proyecto_DLP-lite.docx
Uso:    python _build_project_document.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
PLOTS = RESULTS / "plots"
JMETER = (HERE.parent.parent / "jmeter").resolve()
OUT_PATH = Path(r"c:\SOFTWARE\SEGURIDAD\Documento_Proyecto_DLP-lite.docx")

ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x55, 0x55, 0x55)
INTERP_FILL = "DCE9F7"    # azul  · interpretación
EXPLAIN_FILL = "FDF3D4"   # amarillo · explicabilidad


# --------------------------------------------------------------------------- io
def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def num(value, digits: int = 6, sci_below: float = 1e-3) -> str:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return str(value)
    if x == 0:
        return "0"
    if abs(x) < sci_below:
        return f"{x:.4e}"
    return f"{x:.{digits}f}".rstrip("0").rstrip(".")


_MD = re.compile(r"\*\*(.+?)\*\*|``(.+?)``|`([^`]+?)`")


def strip_md(text: str) -> str:
    return _MD.sub(lambda m: m.group(1) or m.group(2) or m.group(3), text or "")


# --------------------------------------------------------------------- styles
def _set_cell_bg(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color.lstrip("#"))
    tc_pr.append(shd)


def _base_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size in (("Heading 1", 15), ("Heading 2", 12.5), ("Heading 3", 11)):
        st = doc.styles[name]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.color.rgb = ACCENT
        st.paragraph_format.space_before = Pt(12 if size >= 15 else 9)
        st.paragraph_format.space_after = Pt(5)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for section in doc.sections:
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)


def add_title(doc, text, size=18, color=ACCENT, align="center"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if align == "center" else WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    r.font.color.rgb = color
    p.paragraph_format.space_after = Pt(4)


def add_subtitle(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(11.5)
    r.font.color.rgb = GREY
    p.paragraph_format.space_after = Pt(8)


def add_para(doc, text):
    doc.add_paragraph(strip_md(text))


def add_bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(strip_md(it), style="List Bullet")
        p.paragraph_format.space_after = Pt(3)


def add_note_box(doc, label: str, text: str, fill: str) -> None:
    """Caja de color 1×1 (azul=interpretación, amarillo=explicabilidad)."""
    table = doc.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    _set_cell_bg(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(f"{label} ")
    run.bold = True
    run.font.size = Pt(9.5)
    r2 = p.add_run(strip_md(text))
    r2.font.size = Pt(9.5)


def add_table(doc, caption, headers, rows):
    if caption:
        cap = doc.add_paragraph()
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.space_after = Pt(3)
        rc = cap.add_run(strip_md(caption))
        rc.italic = True
        rc.font.size = Pt(9)
        rc.font.color.rgb = GREY
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = True
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(h))
        r.bold = True
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _set_cell_bg(hdr[i], "1F3A5F")
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            r.font.size = Pt(8)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_figure(doc, path: Path, caption: str, width_in: float = 6.5) -> None:
    if not path.exists():
        p = doc.add_paragraph()
        r = p.add_run(f"[FIGURA NO DISPONIBLE: {path.name}]")
        r.italic = True
        r.font.color.rgb = GREY
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(str(path), width=Inches(width_in))
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(6)
        rc = cap.add_run(strip_md(caption))
        rc.italic = True
        rc.font.size = Pt(9)
        rc.font.color.rgb = GREY


# ============================================================ datos estáticos
# Patrones reales del motor regex del sistema (backend/app/services/detectors/patterns.py).
PATTERNS = [
    ("dni_es", "pii", "high", 0.90),
    ("nie_es", "pii", "high", 0.90),
    ("nif_cif_es", "pii", "high", 0.85),
    ("pasaporte_es", "pii", "high", 0.80),
    ("email", "pii", "medium", 0.85),
    ("telefono_es", "pii", "medium", 0.75),
    ("direccion_es", "pii", "medium", 0.70),
    ("fecha_nacimiento", "pii", "medium", 0.80),
    ("iban_es", "pii", "high", 0.92),
    ("password_inline", "credentials", "critical", 0.80),
    ("aws_access_key", "credentials", "critical", 0.98),
    ("github_token", "credentials", "critical", 0.98),
    ("google_api_key", "credentials", "critical", 0.97),
    ("jwt", "credentials", "high", 0.85),
    ("connection_string", "credentials", "critical", 0.90),
    ("private_key_pem", "credentials", "critical", 0.99),
    ("tarjeta_16", "financial", "critical", 0.60),
    ("iban_generic", "financial", "high", 0.80),
    ("nomina", "financial", "high", 0.75),
    ("extracto_bancario", "financial", "medium", 0.70),
]

# Modelos del motor de IA (motor_ia/pipeline/model_specs.py).
MODEL_SPECS = [
    ("OpenMed", "A", "token_classification", "OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1", "—"),
    ("BETO", "B", "token_classification", "dccuchile/bert-base-spanish-wwm-cased", "—"),
    ("BardsAI", "C", "token_classification", "BardsAI/eu-pii-anonimization-multilang-v2", "—"),
    ("Hibrido-1", "D", "hybrid", "OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1", "regex + OpenMed"),
    ("Hibrido-2", "E", "hybrid", "dccuchile/bert-base-spanish-wwm-cased", "regex + spaCy es_core_news_lg + BETO"),
]


# ================================================================ construir
def build() -> Path:
    from pipeline import report_builder  # reutiliza tablas+figuras del motor IA

    comparison = load_json(RESULTS / "model_comparison.json", {"rows": []})
    eda = load_json(RESULTS / "eda_summary.json", {})
    sweeps = {n: load_csv(JMETER / f"sweep_summary_{n}.csv") for n in ("api", "jdbc", "web", "probe")}
    reports = {n: load_json(JMETER / "reports" / n / "statistics.json", {})
               for n in ("api_t50", "api_t100", "jdbc_t100", "web_t100")}

    rows = sorted(comparison.get("rows", []), key=lambda r: r.get("rank", 99))
    best = comparison.get("best_model", "Hibrido-2")
    best_row = next((r for r in rows if r.get("model") == best), {})
    ds = eda.get("dataset", {})
    sizes = ds.get("sizes", {})
    cb = eda.get("class_balance", {})
    ent = eda.get("entities", {})

    doc = Document()
    _base_styles(doc)

    # ------------------------------------------------------------ portada
    add_title(doc, "DLP-lite · Prevención de Pérdida de Datos para PYMES")
    add_subtitle(doc,
                 "Sistema de detección de datos vulnerables en carpetas corporativas · "
                 "Motor de IA (entrenamiento y selección del mejor modelo) · "
                 "Pruebas de rendimiento JMeter")
    add_para(doc,
             "Documento técnico íntegramente basado en los artefactos reales del proyecto. "
             "Se describen el contexto del problema, la arquitectura y el funcionamiento del "
             "sistema (detección de información personal, credenciales y datos financieros en "
             "repositorios de la empresa), el rol del motor de IA —que entrena, evalúa y "
             "selecciona el modelo que alimenta al sistema—, los resultados numéricos del motor "
             "de IA (tablas y figuras a 600 DPI, cada una con su interpretación y su "
             "explicabilidad) y las pruebas de rendimiento en Apache JMeter.")

    doc.add_heading("Resumen ejecutivo", level=1)
    add_bullets(doc, [
        f"El sistema vigila repositorios de la empresa (local, SMB o Google Drive), extrae texto de "
        f"PDF/DOCX/XLSX/CSV/TXT (con OCR opcional) y detecta datos vulnerables mediante 20 patrones "
        f"regex + heurística Luhn + detección semántica y el modelo de IA.",
        f"Taxonomía de datos: 3 categorías (pii, credentials, financial) y 4 niveles de severidad "
        f"(low, medium, high, critical); la remediación automática (cuarentena) se dispara con "
        f"severidad ≥ high.",
        f"El motor de IA entrenó y evaluó {len(MODEL_SPECS)} modelos (3 neuronales + 2 híbridos) sobre "
        f"{ds.get('total_documents', 'n/d'):,} documentos y {cb.get('total_entity_occurrences', 'n/d'):,} "
        f"entidades PII del corpus ai4privacy (es).",
        f"Modelo seleccionado: {best} con F1-macro (CV) = {num(best_row.get('f1_macro'))} y F1 en "
        f"entidades críticas = {num(best_row.get('critical_f1'))}; promovido a production_model/ para "
        f"alimentar al sistema.",
        f"Rendimiento del sistema: el plan JDBC sostiene 0 % de error y ~1 ms de latencia media hasta "
        f"100 hilos (throughput 570.1/s); la API es estable hasta 50 hilos y satura a 100 hilos.",
    ])

    # ------------------------------------------------------------ 1 contexto
    doc.add_heading("1. Contexto, problema y objetivos", level=1)
    add_para(doc,
             "Las PYMES almacenan datos sensibles (datos personales de clientes y empleados, "
             "credenciales de acceso, datos financieros y bancarios) dispersos en carpetas "
             "compartidas, correos y repositorios en la nube. Esta dispersión eleva el riesgo de "
             "fuga de información y de incumplimiento normativo (RGPD/LOPDGDD), pero las soluciones "
             "DLP comerciales suelen ser costosas y pesadas de operar. DLP-lite aborda este problema "
             "con un enfoque ligero, desplegable en una única máquina.")
    add_para(doc,
             "Objetivo del sistema: descubrir de forma continua los ficheros de las carpetas de la "
             "empresa, analizar su contenido, localizar datos vulnerables, cuantificarlos y "
             "remediarlos (etiquetar o poner en cuarentena), dejando evidencia auditable y reportes "
             "exportables.")
    add_para(doc,
             "Objetivo del motor de IA: entrenar y comparar modelos preentrenados en español para la "
             "detección de PII, medir su calidad con un protocolo riguroso (validación cruzada "
             "anidada, test reservado y test externo) y promover automáticamente el mejor modelo para "
             "que sea el que use el sistema en producción.")

    # ------------------------------------------------------- 2 arquitectura
    doc.add_heading("2. Arquitectura y flujo del sistema", level=1)
    add_para(doc, "DLP-lite se compone de un backend FastAPI, un frontend React (Vite), una base de "
                  "datos PostgreSQL con pgvector, una cola Redis/Celery, orquestación n8n, examen "
                  "semántico LangFlow y un motor de IA (dashboard Streamlit + API interna).")
    add_table(doc, "Tabla 2.1. Componentes, servicios y puertos.",
              ["Componente", "Servicio / imagen", "Puerto", "Tecnología"],
              [
                  ["API backend", "dlp-backend", "8000", "FastAPI ≥0.111 + Uvicorn; SQLAlchemy async; asyncpg; Alembic"],
                  ["Frontend SPA", "dlp-frontend", "3000:80 (dev 5173)", "React 18.3 + Vite 5.2 + TS 5.4 + Tailwind 3.4"],
                  ["Base de datos", "pgvector/pgvector:pg16", "5432", "PostgreSQL + extensión pgvector"],
                  ["Caché / cola", "redis:7.2-alpine", "6379", "Redis + Celery 5.4"],
                  ["Orquestación", "n8nio/n8n:1.40", "5678", "n8n (flujos humanos)"],
                  ["Semántico (LLM)", "langflowai/langflow:1.0", "7860", "LangFlow 1.0 (POST /api/v1/run/{flow_id})"],
                  ["Motor IA · UI", "(proceso local)", "8501", "Streamlit ≥1.36 (dashboard 8 pestañas)"],
                  ["Motor IA · API", "(proceso local)", "8502", "FastAPI interno (/detect, /health, /models)"],
              ])
    add_para(doc, "Flujo de un escaneo (ScanPipeline):")
    add_bullets(doc, [
        "Descubrimiento: el scanner recorre el repositorio (SMB/local o Google Drive) aplicando "
        "extensiones incluidas y exclusiones glob.",
        "Escaneo incremental: se calcula SHA-256 de cada archivo; si no cambió respecto al previo, se "
        "omite (ahorro de cómputo).",
        "Extracción: los extractores convierten el archivo a texto (PDF+OCR, DOCX, XLSX, CSV, TXT).",
        "Detección: motor regex (20 patrones) + heurística Luhn + detección semántica (LangFlow) y/o "
        "el modelo del motor de IA; los resultados se fusionan y deduplican por (data_type, snippet).",
        "Persistencia: cada hallazgo se guarda con snippet ofuscado, categoría, severidad, confianza y "
        "origen.",
        "Remediación: según política, se etiqueta o se pone en cuarentena el archivo (severidad ≥ high).",
        "Notificación y auditoría: alertas (email/Slack/Telegram) y registro en la cadena de auditoría "
        "con hash encadenado.",
    ])
    add_para(doc, "Mapa de módulos del backend (backend/app/services/): extractors/ (pdf_ocr, docx, "
                  "spreadsheet, txt), detectors/ (regex_detector, patterns, luhn, semantic, merger), "
                  "scanner/ (smb_scanner, drive_scanner, incremental, rate_limiter), remediation/ "
                  "(policy, quarantine, tagger, notifier), reports/ (word, pdf, excel), además de "
                  "scan_pipeline, kpi_service, scheduler_service, false_positive_service y "
                  "audit_service.")

    # --------------------------------------------- 3 detección en carpetas
    doc.add_heading("3. Detección de datos vulnerables en carpetas de empresa", level=1)

    doc.add_heading("3.1 Repositorios y configuración de escaneo", level=2)
    add_para(doc, "Un repositorio representa una carpeta o unidad de la empresa (tabla repositories: "
                  "name, type, base_path, is_active). Su configuración (repository_configs) controla "
                  "cómo y cuándo se escanea:")
    add_table(doc, "Tabla 3.1. Parámetros de configuración por repositorio (valores por defecto).",
              ["Parámetro", "Valor por defecto", "Función"],
              [
                  ["type", "local / smb / drive", "Origen del repositorio (scanner asociado)"],
                  ["cron_expression", "0 */6 * * *", "Periodicidad del escaneo (Celery Beat)"],
                  ["window_start_hour / end_hour", "1 / 6", "Ventana horaria de ejecución"],
                  ["rate_limit_files_per_min", "120", "Límite de archivos por minuto (no saturar el origen)"],
                  ["max_file_size_mb", "50", "Tamaño máximo de archivo procesado"],
                  ["ocr_dpi", "200", "Resolución para OCR de PDF escaneados"],
                  ["ocr_max_pages", "30", "Máximo de páginas OCR por documento"],
                  ["semantic_threshold", "0.75", "Umbral de confianza de la detección semántica"],
                  ["auto_quarantine", "False", "Cuarentena automática de hallazgos ≥ high"],
                  ["include_extensions", ".pdf/.docx/.xlsx/.csv/.txt", "Extensiones a analizar"],
                  ["exclude_globs", "(vacío)", "Patrones glob de exclusión"],
                  ["custom_regex", "(vacío)", "Patrones regex personalizados por la empresa"],
              ])

    doc.add_heading("3.2 Extracción de texto por formato", level=2)
    add_table(doc, "Tabla 3.2. Formatos soportados y extractor.",
              ["Formato", "Extractor", "Nota"],
              [
                  ["PDF", "pdf_ocr", "Texto nativo; si no hay capa de texto, OCR (Tesseract, dpi 200, máx 30 págs)"],
                  ["DOCX", "docx_extractor", "Párrafos y tablas del documento Word"],
                  ["XLSX / XLS", "spreadsheet", "Celdas de todas las hojas"],
                  ["CSV", "spreadsheet", "Filas/columnas delimitadas"],
                  ["TXT", "txt_extractor", "Texto plano"],
              ])

    doc.add_heading("3.3 Detección: patrones regex del sistema", level=2)
    add_para(doc, f"El motor regex incorpora {len(PATTERNS)} patrones con categoría, severidad y "
                  f"confianza fijas. Se complementa con la validación Luhn para tarjetas y con la "
                  f"detección semántica (opcional).")
    add_table(doc, "Tabla 3.3. Patrones regex del sistema (categoría, severidad y confianza).",
              ["Patrón", "Categoría", "Severidad", "Confianza"],
              [[n, c, s, f"{conf:.2f}"] for n, c, s, conf in PATTERNS])

    doc.add_heading("3.4 Taxonomía de datos y severidad", level=2)
    add_table(doc, "Tabla 3.4. Categorías de datos y severidad.",
              ["Categoría", "Contenido", "Severidad típica"],
              [
                  ["pii", "DNI/NIE, NIF/CIF, pasaporte, email, teléfono, dirección, fecha de nacimiento, IBAN", "medium / high"],
                  ["credentials", "Contraseñas, claves AWS/GitHub/Google, JWT, cadenas de conexión, claves privadas", "critical"],
                  ["financial", "Tarjetas, IBAN genérico, nóminas, extractos bancarios", "high / critical"],
              ])
    add_para(doc, "La severidad se ordena low < medium < high < critical. La política de remediación "
                  "(should_quarantine) marca cuarentena cuando existe auto_quarantine activo y algún "
                  "hallazgo alcanza severidad ≥ high. Estados de un hallazgo: open → reviewing → "
                  "quarantined.")

    doc.add_heading("3.5 Remediación, notificación y auditoría", level=2)
    add_bullets(doc, [
        "Remediación: tag (etiquetado de hallazgos), quarantine (mover el archivo a la zona de "
        "cuarentena) y quarantine_failed (rollback con registro). Los archivos remotos sin ruta local "
        "se etiquetan y alertan.",
        "Notificación: canales email, Slack y Telegram; se emite el peor hallazgo del archivo.",
        "Auditoría: cada acción se registra con request-id y cadena de hash verificable "
        "(scripts/verify_audit_chain.py).",
        "Reportes: exportación Word, PDF y Excel por secciones; falsos positivos: aprendizaje para no "
        "repetir hallazgos ya marcados como tales.",
    ])

    doc.add_heading("3.6 Ejemplo real de escaneo (datos de demostración)", level=2)
    add_para(doc, "El repositorio de demostración (type=local) contiene 5 archivos con datos "
                  "deliberadamente sensibles y uno sin datos. El escaneo los recorre, extrae el texto "
                  "y genera hallazgos reales:")
    add_table(doc, "Tabla 3.5. Archivos de demostración y datos sensibles que contienen.",
              ["Archivo", "Datos sensibles"],
              [
                  ["empresa/clientes.csv", "3 filas: nombre, DNI/NIE, email, teléfono, dirección, fecha de nacimiento, IBAN"],
                  ["empresa/nominas_2025.txt", "Nómina (salario base, IRPF, líquido), nº de cuenta y tarjeta 16 dígitos"],
                  ["empresa/extracto_bancario_abril.txt", "Extracto de cuenta, movimientos, saldo e IBAN"],
                  ["it/config_servidor.txt", "password inline, AWS key, GitHub token, Google API key, cadena PostgreSQL, clave privada PEM"],
                  ["it/notas_varios.txt", "Sin datos sensibles (control negativo)"],
              ])

    # ------------------------------------------------------- 4 motor de IA
    doc.add_heading("4. Motor de IA: entrenamiento y modelos", level=1)
    add_para(doc, "El motor de IA es el subsistema que entrena, evalúa y selecciona el modelo de "
                  "detección de PII que después usa el sistema. Su dashboard (Streamlit, 8 pestañas: "
                  "EDA, Entrenamiento, Hiperparámetros, Selección, Validación cruzada, Estadísticas, "
                  "Reportes, Inferencia) se apoya en artefactos JSON en disco. La API interna (8502) "
                  "expone POST /detect, que el backend consulta; el merger deduplica por "
                  "(data_type, snippet) y, si el modelo no está disponible, el sistema degrada "
                  "explícitamente a heurísticas (source=heuristic_fallback).")
    add_table(doc, "Tabla 4.1. Modelos evaluados (sub-tarea, tipo e identificador HuggingFace).",
              ["Modelo", "Sub-tarea", "Tipo", "HF id", "Componentes"],
              [list(m) for m in MODEL_SPECS])
    add_table(doc, "Tabla 4.2. Corpus de entrenamiento (ai4privacy/pii-masking-400k, es).",
              ["Métrica", "Valor"],
              [
                  ["Documentos totales", f"{ds.get('total_documents', 'n/d'):,}"],
                  ["Train / Validation / Test", f"{sizes.get('train', 'n/d'):,} / {sizes.get('validation', 'n/d'):,} / {sizes.get('test', 'n/d'):,}"],
                  ["Proporciones objetivo", f"{ds.get('split_ratios', {}).get('train')} / {ds.get('split_ratios', {}).get('validation')} / {ds.get('split_ratios', {}).get('test')}"],
                  ["Etiquetas únicas", str(ent.get("unique_labels", "n/d"))],
                  ["Entidades PII totales", f"{cb.get('total_entity_occurrences', 'n/d'):,}"],
                  ["Caracteres totales", f"{cb.get('total_characters', 'n/d'):,}"],
                  ["Ratio de caracteres PII", num(cb.get("pii_char_ratio"))],
                  ["Documentos sin PII", f"{cb.get('documents_without_pii', 'n/d'):,}"],
                  ["Semilla", str(eda.get("seed", "n/d"))],
                  ["Duplicados exactos / únicos", f"{eda.get('duplicates', {}).get('exact_duplicate_texts', 'n/d')} / {eda.get('duplicates', {}).get('unique_texts', 'n/d')}"],
              ])
    lc = ent.get("label_counts", {})
    if lc:
        add_table(doc, "Tabla 4.3. Conteo de entidades por etiqueta en el corpus.",
                  ["Etiqueta", "Conteo"],
                  [[k, f"{v:,}"] for k, v in sorted(lc.items(), key=lambda x: -x[1])])
    ext = eda.get("external_dataset", {})
    add_para(doc, f"Conjunto de evaluación externo: {ext.get('name', 'n/d')} "
                  f"({ext.get('language', 'n/d')}), {ext.get('documents', 'n/d')} documentos; se usa "
                  f"solo como test externo. Tipos evaluables: "
                  f"{', '.join(ext.get('evaluable_normalized_types', []))}.")

    # -------------------------------------- 5 resultados del motor de IA
    doc.add_heading("5. Resultados del motor de IA (tablas y figuras)", level=1)
    add_para(doc, "Las tablas y figuras siguientes se obtienen directamente del motor de IA "
                  "(build_blocks), por lo que coinciden con el material exportable a Excel/Word/PDF. "
                  "Cada elemento incluye su interpretación (caja azul) y su explicabilidad (caja "
                  "amarilla). Las figuras proceden de results/plots/ a 600 DPI.")

    blocks = report_builder.build_blocks()
    t_i = 0
    f_i = 0
    for block in blocks:
        kind = block["type"]
        if kind == "title":
            add_title(doc, strip_md(block["text"]), size=12.5, align="left")
        elif kind == "heading":
            doc.add_heading(strip_md(block["text"]), level=2)
        elif kind == "para":
            add_para(doc, block["text"])
        elif kind == "bullets":
            add_bullets(doc, block["items"])
        elif kind == "table":
            t_i += 1
            caption = re.sub(r"^Tabla\s+\d+\.", f"Tabla 5.{t_i}.", block["caption"])
            frame = block.get("df")
            headers = [str(c) for c in frame.columns] if frame is not None else []
            body = []
            if frame is not None:
                for _, r in frame.iterrows():
                    body.append(["—" if (v is None or (isinstance(v, float) and v != v)) else str(v)
                                 for v in r.tolist()])
            add_table(doc, caption, headers, body)
            add_note_box(doc, "Interpretación.", block.get("interpretation", ""), INTERP_FILL)
            add_note_box(doc, "Explicabilidad.", block.get("explainability", ""), EXPLAIN_FILL)
        elif kind == "figure":
            f_i += 1
            caption = re.sub(r"^Figura\s+\d+\.", f"Figura 5.{f_i}.", block["caption"])
            add_figure(doc, Path(block["path"]), caption, width_in=6.4)
            add_note_box(doc, "Interpretación.", block.get("interpretation", ""), INTERP_FILL)
            add_note_box(doc, "Explicabilidad.", block.get("explainability", ""), EXPLAIN_FILL)

    # 5.x ROC/PR y matrices de confusión (modelos neuronales)
    doc.add_heading("5.8 Curvas ROC/PR y matrices de confusión (modelos neuronales)", level=2)
    for model_name in ("OpenMed", "BETO", "BardsAI"):
        add_figure(doc, PLOTS / f"roc_pr_{model_name}.png",
                   f"Figura 5.r. Curvas ROC y Precision-Recall · {model_name}.", width_in=5.8)
        add_note_box(doc, "Interpretación.",
                     "Las curvas ROC/PR resumen la relación sensibilidad/especificidad por umbral; un "
                     "área baja indica poca capacidad de separar PII del texto no sensible con este "
                     "presupuesto de cómputo.", INTERP_FILL)
        add_note_box(doc, "Explicabilidad.",
                     "Calculadas sobre las predicciones por token del test reservado; se incluyen solo "
                     "en los modelos neuronales (los híbridos combinan reglas y no exponen una "
                     "probabilidad única por clase).", EXPLAIN_FILL)
        add_figure(doc, PLOTS / f"confusion_matrix_{model_name}.png",
                   f"Figura 5.c. Matriz de confusión · {model_name}.", width_in=5.8)
        add_note_box(doc, "Interpretación.",
                     "La matriz contrapone etiquetas reales y predichas; la fuerte diagonal ausente "
                     "refleja el desbalance (clase O dominante) y los falsos positivos.", INTERP_FILL)
        add_note_box(doc, "Explicabilidad.",
                     "Recuento de aciertos por clase sobre el test reservado; el desbalance de clases "
                     "explica por qué el F1-macro absoluto es pequeño.", EXPLAIN_FILL)

    # ------------------------------------------------------- 6 JMeter
    doc.add_heading("6. Pruebas de rendimiento (Apache JMeter 5.6.3)", level=1)
    add_para(doc, "Se ejecutaron tres planes parametrizables (-Jthreads=N -Jramp=S -Jloops=L) sobre "
                  "DLP-lite en local. Se reproducen los resúmenes de barrido (sweep) y los informes "
                  "estadísticos por transacción (reports/*/statistics.json).")
    add_table(doc, "Tabla 6.1. Planes de prueba JMeter.",
              ["Plan", "Objetivo", "Tipo de carga"],
              [
                  ["01_jdbc_postgres.jmx", "PostgreSQL (JDBC directo, pool dlpPool)",
                   "SELECT/INSERT/DELETE + agregación JOIN sobre files / data_findings"],
                  ["02_api_model.jmx", "API REST del backend (login JWT + lecturas + CRUD)",
                   "1 hilo = 1 usuario (loadtest_N@example.com); login 1 vez; lecturas files/findings/dashboard/repositories; CRUD repositorio"],
                  ["03_frontend_web.jmx", "Frontend web SPA (Vite dev server 5173)",
                   "index.html + bundles SPA + llamadas API vía proxy /api"],
              ])

    def sweep_table(name, caption):
        rs = sweeps.get(name) or []
        if not rs:
            return
        hdr = [h.strip('"') for h in rs[0].keys()]
        pretty = {"plan": "Plan", "threads": "Hilos", "loops": "Loops", "samples": "Muestras",
                  "errors": "Errores", "error_pct": "Err %", "dur_s": "Dur (s)", "wall_s": "Wall (s)",
                  "throughput": "Throughput", "avg_ms": "Avg (ms)", "p50_ms": "p50", "p90_ms": "p90",
                  "p95_ms": "p95", "p99_ms": "p99", "max_ms": "Máx"}
        add_table(doc, caption, [pretty.get(h, h) for h in hdr],
                  [[str(r.get(h, "")) for h in hdr] for r in rs])

    doc.add_heading("6.1 Barridos de carga (sweep summary)", level=2)
    sweep_table("api", "Tabla 6.2. Barrido API (login + lecturas): hilos 10 → 100.")
    sweep_table("jdbc", "Tabla 6.3. Barrido JDBC (PostgreSQL): hilos 10 → 100.")
    sweep_table("web", "Tabla 6.4. Barrido frontend web (SPA): hilos 10 → 100.")
    sweep_table("probe", "Tabla 6.5. Prueba sonda (probe) de línea base.")

    doc.add_heading("6.2 Informes estadísticos por transacción", level=2)
    titles = {"api_t50": "Tabla 6.6. Informe API a 50 hilos (api_t50).",
              "api_t100": "Tabla 6.7. Informe API a 100 hilos (api_t100) — saturación.",
              "jdbc_t100": "Tabla 6.8. Informe JDBC a 100 hilos (jdbc_t100).",
              "web_t100": "Tabla 6.9. Informe frontend web a 100 hilos (web_t100)."}
    for name, caption in titles.items():
        stats = reports.get(name, {})
        if not stats:
            continue
        body = [[tx, str(s.get("sampleCount", "")), str(s.get("errorCount", "")),
                 num(s.get("errorPct"), 3), num(s.get("meanResTime"), 2), num(s.get("medianResTime"), 2),
                 num(s.get("pct2ResTime"), 2), num(s.get("throughput"), 3)]
                for tx, s in stats.items()]
        add_table(doc, caption,
                  ["Transacción", "Muestras", "Errores", "Err %", "Media (ms)", "Mediana (ms)", "p95 (ms)", "Throughput/s"],
                  body)
    add_para(doc, "Lectura: JDBC mantiene 0 % de error y ~1 ms hasta 100 hilos (570.1/s). La API es "
                  "estable (0 % error) hasta 50 hilos, degrada a 60 hilos y satura a 100 hilos "
                  "(95.96 % de error). El frontend web muestra ~8–11 % de error atribuible a las "
                  "llamadas API internas de la SPA, no a la entrega de recursos estáticos.")

    # --------------------------------------------------- 7 fuentes/limitaciones
    doc.add_heading("7. Fuentes de datos reales y limitaciones", level=1)
    add_bullets(doc, [
        "Sistema: backend/app/** (patrones, pipeline, configuración, taxonomía), demo-data/**, "
        "backend/scripts/seed_demo.py.",
        "Motor de IA: motor_ia/results/*.json|*.csv y motor_ia/results/plots/*.png (600 DPI).",
        "JMeter: ../jmeter/sweep_summary_*.csv y ../jmeter/reports/*/statistics.json.",
    ])
    doc.add_heading("Limitaciones", level=2)
    add_bullets(doc, [
        "El corpus de entrenamiento (ai4privacy) es SINTÉTICO; no garantiza el mismo rendimiento "
        "sobre PII real.",
        "El test externo (mapa-eur-lex-pii) solo contiene 2 documentos en español; su F1 no es "
        "comparable con el de ai4privacy.",
        "La ejecución del motor de IA usó un presupuesto reducido (CPU, subconjunto de documentos y "
        "1 época), lo que limita el F1 absoluto y la potencia de las pruebas estadísticas.",
        "Las pruebas JMeter se ejecutaron en un único host local; los valores absolutos de latencia y "
        "throughput dependen del hardware. n8n/LangFlow no estaban desplegados durante la medición.",
    ])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    return OUT_PATH


if __name__ == "__main__":
    print(f"OK -> {build()}")
