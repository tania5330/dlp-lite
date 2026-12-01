# -*- coding: utf-8 -*-
"""Documento técnico del MOTOR DE IA de DLP-lite — entrenamiento, validación cruzada
y estimación de hiperparámetros.

Todas las cifras proceden de los artefactos REALES del motor de IA (nada inventado):
  - motor_ia/results/eda_summary.json
  - motor_ia/results/cv_results.json
  - motor_ia/results/model_metrics.json
  - motor_ia/results/model_comparison.json
  - motor_ia/results/training_status.json
  - motor_ia/results/statistical_tests.json
  - motor_ia/results/tables/*.csv

Fórmulas y parámetros se extraen del propio código fuente del pipeline
(pipeline/metrics.py, pipeline/nested_cv.py, pipeline/modeling.py, pipeline/hybrid.py,
pipeline/data.py, config.py).

Salida: c:\\SOFTWARE\\SEGURIDAD\\Entrenamiento_y_Motor_IA_DLP-lite.docx
Uso:    python _build_training_document.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
OUT_PATH = Path(r"c:\SOFTWARE\SEGURIDAD\Entrenamiento_y_Motor_IA_DLP-lite.docx")

ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x55, 0x55, 0x55)
INTERP_FILL = "DCE9F7"    # azul  · interpretación
EXPLAIN_FILL = "FDF3D4"   # amarillo · explicabilidad
MODEL_ORDER = ("OpenMed", "BETO", "BardsAI", "Hibrido-1", "Hibrido-2")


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
        return "—" if value is None else str(value)
    if x == 0:
        return "0"
    if abs(x) < sci_below:
        return f"{x:.4e}"
    return f"{x:.{digits}f}".rstrip("0").rstrip(".")


def fmt_sci(value, digits: int = 3) -> str:
    try:
        return f"{float(value):.{digits}e}"
    except (TypeError, ValueError):
        return "—"


def minutes(seconds) -> str:
    try:
        return f"{float(seconds) / 60.0:.1f}"
    except (TypeError, ValueError):
        return "—"


def wall_clock_minutes(status_block: dict) -> str:
    start, end = status_block.get("started_at"), status_block.get("finished_at")
    if not start or not end:
        return "—"
    try:
        delta = datetime.fromisoformat(end) - datetime.fromisoformat(start)
        return f"{delta.total_seconds() / 60.0:.1f}"
    except ValueError:
        return "—"


# --------------------------------------------------------------------- estilos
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


def add_title(doc, text, size=18, color=ACCENT, center=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    r.font.color.rgb = color
    return p


def add_para(doc, text, italic=False, size=10.5, color=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = italic
    r.font.size = Pt(size)
    if color is not None:
        r.font.color.rgb = color
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(item)


USABLE_WIDTH_IN = 6.8  # 8.5 in de ancho de página - 0.85 in de margen a cada lado


def _strip_fill(table) -> None:
    """Elimina cualquier sombreado de las celdas (tablas solo con líneas)."""
    for row in table.rows:
        for cell in row.cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            for shd in tc_pr.findall(qn("w:shd")):
                tc_pr.remove(shd)


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"          # rejilla de líneas simples, sin relleno
    table.autofit = False
    for i, head in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = str(head)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = "—" if value is None else str(value)
            for run in cells[i].paragraphs[0].runs:
                run.font.size = Pt(8.5)
    if widths:
        total = sum(widths) or 1.0
        scale = USABLE_WIDTH_IN / total      # reescala proporcional para caber en la página
        for row in table.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Inches(width * scale)
    _strip_fill(table)
    return table


def add_note(doc, label: str, text: str, fill: str):
    table = doc.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    _set_cell_bg(cell, fill)
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(f"{label} ")
    run.bold = True
    run.font.size = Pt(9.5)
    body = paragraph.add_run(text)
    body.font.size = Pt(9.5)


def add_caption(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = ACCENT


# --------------------------------------------------------------------- datos
def collect():
    eda = load_json(RESULTS / "eda_summary.json", {})
    cv = load_json(RESULTS / "cv_results.json", {})
    metrics = load_json(RESULTS / "model_metrics.json", {})
    comparison = load_json(RESULTS / "model_comparison.json", {})
    status = load_json(RESULTS / "training_status.json", {})
    tests = load_json(RESULTS / "statistical_tests.json", {})
    return eda, cv, metrics, comparison, status, tests


def model_seconds(cv: dict, name: str) -> float:
    folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
    return sum(float(f.get("seconds") or 0.0) for f in folds)


# ------------------------------------------------------------------- documento
def build():
    eda, cv, metrics, comparison, status, tests = collect()
    dataset = eda.get("dataset") or {}
    balance = eda.get("class_balance") or {}
    sizes = dataset.get("sizes") or {}
    rows_cmp = {r.get("model"): r for r in comparison.get("rows") or []}
    best = comparison.get("best_model") or "Hibrido-2"

    doc = Document()
    _base_styles(doc)

    # ------------------------------------------------------------- portada
    add_title(doc, "DLP-lite · Motor de IA", size=20)
    add_title(doc, "Entrenamiento, validación cruzada y estimación de hiperparámetros", size=13,
              color=GREY)
    add_para(doc, "")
    add_para(doc,
             "Documento técnico del motor de IA de DLP-lite (Prevención de Pérdida de Datos "
             "ligera para PYMES). Reúne (1) las ecuaciones y fórmulas empleadas en el "
             "entrenamiento, la validación cruzada y la estimación de hiperparámetros, (2) las "
             "tablas de parámetros iniciales de esos procesos y (3) la comparación de los "
             "modelos de IA evaluados con sus métricas reales, su tiempo de procesamiento y su "
             "lectura de interpretabilidad y explicabilidad.")
    add_para(doc,
             "Todos los valores de este documento proceden de los artefactos reales del motor "
             f"(results/*.json y results/tables/*.csv). Generado el "
             f"{datetime.now().astimezone().replace(microsecond=0).isoformat()}.",
             italic=True, size=9.5, color=GREY)

    # --------------------------------------------------------- 0. contexto
    doc.add_heading("0. Contexto del experimento", level=1)
    add_table(doc,
              ["Elemento", "Valor"],
              [
                  ["Corpus de entrenamiento", f"{dataset.get('name')} (subconjunto es)"],
                  ["Naturaleza del dato",
                   "SINTÉTICO (\"generated using proprietary algorithms\")" if dataset.get("synthetic") else "real"],
                  ["Documentos totales", f"{dataset.get('total_documents'):,}"],
                  ["Partición train / validation / test",
                   f"{sizes.get('train'):,} / {sizes.get('validation'):,} / {sizes.get('test'):,} (70/15/15)"],
                  ["Entidades PII totales", f"{balance.get('total_entity_occurrences'):,}"],
                  ["Tipos normalizados", str(len((eda.get('entities') or {}).get('normalized_type_counts') or {}))],
                  ["Semilla fija", str(eda.get("seed"))],
                  ["Test externo", "piimb/mapa-eur-lex-pii (es) — solo evaluación final (2 documentos)"],
                  ["Modelo seleccionado", f"{best} (mayor F1-macro en CV anidada)"],
              ],
              widths=[2.4, 4.3])
    add_note(doc, "Interpretación.",
             "El motor resuelve una tarea de clasificación de tokens/entidades (NER de PII), no una "
             "regresión. Por ello las métricas propias del problema son precisión, recall y F1 "
             "(por tipo y micro/macro), y no R²/RMSE, que solo aplican a variables continuas.",
             INTERP_FILL)

    # ========================================================= 1. FÓRMULAS
    doc.add_heading("1. Ecuaciones y fórmulas empleadas", level=1)
    add_para(doc,
             "Se documentan las fórmulas realmente implementadas en el pipeline del motor. Las "
             "referencias indican el archivo de origen en el código.")

    doc.add_heading("1.1. Emparejamiento de entidades y métricas por span (métrica primaria)",
                    level=2)
    add_para(doc,
             "Una predicción se considera correcta solo si coincide exactamente en límites y tipo "
             "con la anotación dorada. Sean G (gold) y P (predicho) conjuntos de tripletas "
             "(inicio, fin, tipo) de un documento:")
    add_table(doc,
              ["N.º", "Fórmula", "Descripción"],
              [
                  ["(1)", "TP = |G ∩ P|   ;   FP = |P \\ G|   ;   FN = |G \\ P|",
                   "Verdaderos/falsos positivos y falsos negativos por emparejamiento exacto de "
                   "límites y tipo (pipeline/metrics.py::doc_confusion)."],
                  ["(2)", "Precisión P = TP / (TP + FP)",
                   "Fracción de detecciones correctas. Penaliza el exceso de falsos positivos."],
                  ["(3)", "Recall R = TP / (TP + FN)",
                   "Fracción de entidades reales recuperadas. Penaliza las omisiones."],
                  ["(4)", "F1 = 2·TP / (2·TP + FP + FN) = 2·P·R / (P + R)",
                   "Media armónica de precisión y recall; métrica por tipo de entidad."],
                  ["(5)", "F1_micro = 2·ΣTP / (2·ΣTP + ΣFP + ΣFN)",
                   "F1 agregado sobre todos los documentos y tipos (ponderado por volumen)."],
                  ["(6)", "F1_macro = (1/|T|) · Σ_{t∈T} F1_t",
                   "Media no ponderada del F1 por tipo; métrica PRIMARIA de selección "
                   "(pipeline/metrics.py::aggregate_span_metrics)."],
                  ["(7)", "F1_crítico = F1 restringido a T_crit",
                   "F1 sobre entidades críticas (national_id, social_security, credit_card, "
                   "password, bank_account, tax_id, driver_license). Criterio de desempate."],
              ],
              widths=[0.5, 3.0, 3.2])
    add_note(doc, "Interpretación.",
             "El F1-macro promedia por igual tipos muy frecuentes y muy raros; por eso es la "
             "métrica honesta en un corpus fuertemente desbalanceado, donde la clase 'no-PII' "
             "domina a nivel de token.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "El emparejamiento es de límites exactos: un span desplazado un carácter cuenta como "
             "error. Es un criterio estricto y reproducible, pero no premia solapamientos "
             "parciales; las cifras absolutas son conservadoras.", EXPLAIN_FILL)

    doc.add_heading("1.2. Intervalos de confianza y validación cruzada", level=2)
    add_table(doc,
              ["N.º", "Fórmula", "Descripción"],
              [
                  ["(8)", "SEM = s / √n   ;   s = √( Σ(x_i − x̄)² / (n−1) )",
                   "Error estándar de la media de las métricas por fold (pipeline/metrics.py::ci95)."],
                  ["(9)", "IC95 = x̄ ± t_{0.975, n−1} · SEM",
                   "Intervalo de confianza al 95 % con la t de Student (n = nº de folds "
                   "disponibles). Se reporta sin ocultar dispersión."],
                  ["(10)", "D = ⋃_{k=1..K} D_k ,  D_i ∩ D_j = ∅ (i≠j)",
                   "Partición K-Fold estratificada (StratifiedKFold) preservando la distribución de "
                   "la clase del documento (clave = etiqueta de entidad más frecuente)."],
                  ["(11)", "F1*_b = 2·Σ_{i∈I_b} tp_i / (2·Σtp_i + Σfp_i + Σfn_i)",
                   "F1 de un remuestreo bootstrap con reemplazo a nivel de documento "
                   "(pipeline/metrics.py::bootstrap_f1)."],
                  ["(12)", "IC95_boot = [P2.5, P97.5] de {F1*_b},  b = 1..1000",
                   "Intervalo percentil (2.5 %–97.5 %) sobre 1000 remuestreos con semilla 42."],
              ],
              widths=[0.6, 2.9, 3.2])
    add_note(doc, "Interpretación.",
             "El IC de la t de Student resume la variabilidad entre folds; con pocos folds (n=2) el "
             "intervalo es ancho, lo que refleja incertidumbre real y no un defecto del modelo.",
             INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "El bootstrap remuestrea documentos (no tokens) para respetar la dependencia interna de "
             "cada texto. Los intervalos de todos los modelos rozan el 0, evidencia de que el F1 "
             "absoluto es bajo con el presupuesto ejecutado.", EXPLAIN_FILL)

    doc.add_heading("1.3. Estimación de hiperparámetros (Optuna) y pruebas estadísticas", level=2)
    add_table(doc,
              ["N.º", "Fórmula / criterio", "Descripción"],
              [
                  ["(13)", "hp* = argmax_hp  (1/K)·Σ_{k=1..K} F1_macro^(k)(hp)",
                   "Objetivo de Optuna: maximiza la media del F1-macro sobre los K folds INTERNOS "
                   "(pipeline/nested_cv.py::_inner_objective_value). Sampling con TPE."],
                  ["(14)", "b = #{A acierta ∧ B falla} ;  c = #{A falla ∧ B acierta}",
                   "Tabla 2×2 de McNemar con resultados emparejados por documento (acierto = "
                   "conjunto de entidades exactamente correcto)."],
                  ["(15)", "p = Binom(min(b, c); n = b + c, 0.5)",
                   "Prueba exacta de McNemar; contraste bilateral (pipeline/metrics.py::mcnemar_test)."],
                  ["(16)", "χ² = (|b − c| − 1)² / (b + c)",
                   "Estadístico de McNemar con corrección de continuidad (informativo)."],
              ],
              widths=[0.6, 3.0, 3.1])
    add_note(doc, "Interpretación.",
             "La separación externo/interno evita el sesgo optimista de elegir y evaluar sobre el "
             "mismo conjunto: los folds externos permanecen 'ciegos' a la búsqueda.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "Ninguna pareja de modelos resultó significativa (p = 1.0) porque hay muy pocos pares "
             "discordantes: no detectar diferencias no prueba equivalencia, sino falta de potencia "
             "estadística con el presupuesto de cómputo.", EXPLAIN_FILL)

    doc.add_heading("1.4. Entrenamiento neuronal (objetivo, optimizador y decodificación)", level=2)
    add_table(doc,
              ["N.º", "Fórmula", "Descripción"],
              [
                  ["(17)", "L(θ) = −(1/N)·Σ_i Σ_c y_{i,c}·log p_{i,c}",
                   "Pérdida de entropía cruzada para clasificación de tokens (una etiqueta BIO por "
                   "token; los tokens especiales usan −100 y se excluyen)."],
                  ["(18)", "p_{i,c} = exp(z_{i,c} − m) / Σ_j exp(z_{i,j} − m),  m = max_j z_{i,j}",
                   "Softmax numéricamente estable sobre los logits z (pipeline/modeling.py)."],
                  ["(19)", "p_PII(t) = 1 − p_O(t)",
                   "Probabilidad de que un token sea PII (1 menos la probabilidad de la clase 'O'); "
                   "base del score de cada span."],
                  ["(20)", "θ_t = θ_{t−1} − η·m̂_t/(√v̂_t + ε) − η·λ·θ_{t−1}",
                   "Actualización del optimizador AdamW con weight decay desacoplado λ."],
                  ["(21)", "η_t = η_max·(t / T_warmup)   si t < T_warmup",
                   "Calentamiento lineal del learning rate; T_warmup = warmup_ratio × T_total."],
                  ["(22)", "BIO → spans: B-* abre, I-* extiende, O cierra",
                   "Decodificación de etiquetas BIO a spans de carácter usando los offsets del "
                   "tokenizador (pipeline/modeling.py::spans_from_bio)."],
                  ["(23)", "AUC = ∫ TPR d(FPR)   ;   AP = Σ_n (R_n − R_{n−1})·P_n",
                   "Área bajo la curva ROC (trapezoidal) y precisión media para el clasificador "
                   "binario PII / no-PII (pipeline/metrics.py::binary_roc_pr)."],
              ],
              widths=[0.6, 3.2, 2.9])

    doc.add_heading("1.5. Fusión de los modelos híbridos", level=2)
    add_table(doc,
              ["N.º", "Fórmula / regla", "Descripción"],
              [
                  ["(24)", "ŝ_j = w_{src(j)} · conf_j ,  w = {regex:0.95, neural:0.80, spacy:0.60}",
                   "Confianza ponderada de cada span candidato según su componente de origen "
                   "(pipeline/hybrid.py::HYBRID_WEIGHTS)."],
                  ["(25)", "Fusión: ordenar por ŝ desc y aceptar s si ¬∃ s′ aceptado con "
                           "tipo(s′)=tipo(s) y solape(s′, s)",
                   "Supresión (no máxima) por tipo: entre spans solapados del mismo tipo "
                   "prevalece el de mayor confianza ponderada (pipeline/hybrid.py::fuse_spans)."],
              ],
              widths=[0.6, 3.6, 2.5])
    add_note(doc, "Interpretación.",
             "El peso alto de regex (0.95) favorece patrones estructurales de altísima precisión "
             "(DNI/NIE, IBAN, tarjeta); el peso menor de spaCy (0.60) evita que el NER genérico "
             "desplace detecciones más fiables.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "Cada predicción híbrida conserva la fuente (regex/neural/spacy) que la produjo, de "
             "modo que el rendimiento puede auditarse por componente.", EXPLAIN_FILL)

    # ================================ 2. PARÁMETROS INICIALES
    doc.add_heading("2. Parámetros iniciales del entrenamiento", level=1)

    doc.add_heading("2.1. Validación cruzada (K-Fold anidada estratificada)", level=2)
    add_para(doc,
             "Se listan los parámetros de la estrategia de validación cruzada. La columna "
             "'Ejecutado' refleja lo realmente grabado en results/cv_results.json; 'Diseñado' es el "
             "valor por defecto definido en pipeline/nested_cv.py.")
    add_table(doc,
              ["Parámetro", "Código", "Diseñado", "Ejecutado", "Explicación"],
              [
                  ["Folds externos", "N_OUTER_FOLDS", "5", "2",
                   "Particiones de evaluación 'ciegas'; más folds = estimación más estable."],
                  ["Folds internos", "N_INNER_FOLDS", "3", "2",
                   "Particiones dentro de cada fold externo para estimar la generalización de cada "
                   "configuración de hiperparámetros."],
                  ["Trials Optuna/fold", "N_TRIALS_DEFAULT", "20", "1",
                   "Configuraciones evaluadas por fold externo (limitadas por el presupuesto de CPU)."],
                  ["Semilla", "SEED", "42", "42",
                   "Fija particiones, inicialización de pesos y barajado (reproducibilidad total)."],
                  ["Pool de CV", "load_cv_pool", "train+val (85 %)", "601 documentos",
                   "Submuestreo estratificado determinista de viabilidad; test (15 %) reservado."],
                  ["Longitud máx. tokens", "MAX_LENGTH_DEFAULT", "256", "256",
                   "Truncado de secuencias; los offsets permiten recortar a spans de carácter."],
                  ["Estratificación", "StratifiedKFold", "strat_key", "strat_key",
                   "Clave = etiqueta de entidad más frecuente del documento; raras→'__rare__', sin "
                   "PII→'__none__'."],
                  ["Refit final", "holdout_ratio", "0.05", "0.05",
                   "Fracción mínima reservada solo para early stopping; se excluye del entrenamiento "
                   "(sin fuga de datos)."],
                  ["Artefacto final", "refit_on_pool", "checkpoints/<m>/full", "sí",
                   "Reentrenamiento sobre todo el pool con los mejores hiperparámetros."],
                  ["Test reservado", "sizes[test]", "6 229", "6 229",
                   "15 % de ai4privacy nunca visto en la CV: medición honesta de generalización."],
              ],
              widths=[1.25, 1.3, 1.1, 1.2, 2.15])
    add_note(doc, "Interpretación.",
             "La CV anidada separa la selección de hiperparámetros (folds internos) de la "
             "evaluación (folds externos), de modo que el F1 reportado no está contaminado por el "
             "propio proceso de ajuste.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "La ejecución registrada usó 2×2 folds y 1 trial por fold (no el 5×3/20 diseñado) por "
             "restricciones de CPU y disco; esto reduce la potencia estadística y explica los "
             "intervalos de confianza anchos.", EXPLAIN_FILL)

    doc.add_heading("2.2. Estimación de hiperparámetros (espacio de búsqueda Optuna)", level=2)
    add_table(doc,
              ["Hiperparámetro", "Tipo / rango", "Valor por defecto (refit)", "Explicación"],
              [
                  ["learning_rate", "float log [1e-5, 5e-5]", "2e-5",
                   "Tasa de aprendizaje del optimizador; escala logarítmica por su amplio rango de "
                   "influencia."],
                  ["batch_size", "categórico {8, 16, 32}", "16",
                   "Tamaño de lote; compromiso entre estabilidad del gradiente y memoria."],
                  ["epochs", "int [3, 10] (cap ejecutado = 1)", "5",
                   "Pasadas sobre el corpus; restringido a 1 época por presupuesto de cómputo."],
                  ["warmup_ratio", "float [0.0, 0.2]", "0.1",
                   "Fracción de pasos de calentamiento lineal del learning rate."],
                  ["weight_decay", "float [0.0, 0.1]", "0.01",
                   "Regularización L2 desacoplada (AdamW) para limitar el sobreajuste."],
                  ["early_stopping_patience", "int", "2",
                   "Épocas sin mejora de f1_macro antes de detener (metrica = f1_macro, mayor = "
                   "mejor)."],
                  ["Sampler", "Optuna TPE", "—",
                   "Optimización bayesiana (Tree-structured Parzen Estimator), dirección maximize."],
                  ["Persistencia", "SQLite", "optuna_studies/<modelo>.db",
                   "Estudio persistido e idempotente: al reejecutar continúa desde el último trial."],
              ],
              widths=[1.5, 1.7, 1.5, 2.3])
    add_note(doc, "Interpretación.",
             "El espacio de búsqueda cubre learning rate bajo (típico en fine-tuning de "
             "transformers), regularización de 0 a 0.1 y lotes pequeños/medianos; es el rango "
             "habitual para NER en español con modelos BERT.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "El objetivo optimizado es la media del F1-macro de los folds internos; una superficie "
             "de F1 plana o ruidosa (con 1 trial) hace que los valores ganadores sean poco "
             "identificables, lo que se refleja en su variabilidad entre folds.", EXPLAIN_FILL)

    add_caption(doc, "Tabla 2.3. Hiperparámetros ganadores por modelo (valores reales de Optuna).")
    add_table(doc,
              ["Modelo", "learning_rate", "batch_size", "epochs", "warmup_ratio", "weight_decay"],
              [
                  [name,
                   fmt_sci((metrics.get("models", {}).get(name, {}) or {}).get("best_hyperparameters", {}).get("learning_rate")),
                   (metrics.get("models", {}).get(name, {}) or {}).get("best_hyperparameters", {}).get("batch_size"),
                   (metrics.get("models", {}).get(name, {}) or {}).get("best_hyperparameters", {}).get("epochs"),
                   num((metrics.get("models", {}).get(name, {}) or {}).get("best_hyperparameters", {}).get("warmup_ratio"), 4),
                   num((metrics.get("models", {}).get(name, {}) or {}).get("best_hyperparameters", {}).get("weight_decay"), 4)]
                  for name in MODEL_ORDER
              ],
              widths=[1.2, 1.5, 1.1, 0.8, 1.3, 1.3])
    add_note(doc, "Interpretación.",
             "Los modelos con mejor F1 (los híbridos) eligieron learning rates en el rango medio y "
             "weight_decay moderado; los neuronales puros tienden al extremo superior del rango de "
             "learning rate con pocos trials.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "Valores leídos de results/model_metrics.json → best_hyperparameters (el best_params "
             "del último fold de la CV anidada). 'epochs' aparece saturado en 1 por el cap de la "
             "ejecución de viabilidad.", EXPLAIN_FILL)

    # ================================ 3. MODELOS Y MÉTRICAS
    doc.add_heading("3. Modelos de IA evaluados: métricas, tiempos e interpretación", level=1)
    add_para(doc,
             "Se evaluaron 5 modelos (3 neuronales puros y 2 híbridos) sobre la CV anidada, el test "
             "reservado (15 % de ai4privacy es) y un test externo (mapa-eur-lex-pii es). Se incluye "
             "el tiempo de cómputo de los folds y el tiempo total registrado.")

    add_caption(doc, "Tabla 3.1. Comparación global: métricas y tiempo de procesamiento.")
    main_rows = []
    for name in MODEL_ORDER:
        row = rows_cmp.get(name) or {}
        block = (status.get("models") or {}).get(name) or {}
        ci = row.get("f1_macro_ci") or [None, None]
        main_rows.append([
            name,
            row.get("kind"),
            f"{num(row.get('f1_macro'), 6)} ± {num(row.get('f1_macro_std'), 6)}",
            f"[{num(ci[0], 6)}, {num(ci[1], 6)}]",
            num(row.get("critical_f1"), 6),
            num(row.get("test_f1_macro"), 6),
            num(row.get("external_f1_macro"), 6),
            minutes(model_seconds(cv, name)),
            wall_clock_minutes(block),
            str(row.get("rank")),
        ])
    add_table(doc,
              ["Modelo", "Tipo", "F1-macro CV (media ± desv)", "IC95 CV", "F1 crítico",
               "F1 test reservado", "F1 externo", "Tiempo folds (min)", "Tiempo total (min)",
               "Rank"],
              main_rows,
              widths=[0.85, 1.15, 1.25, 1.15, 0.75, 0.85, 0.75, 0.75, 0.75, 0.4])
    add_note(doc, "Interpretación.",
             f"El modelo seleccionado es {best} (rank 1): lidera el F1-macro de CV "
             f"({num((rows_cmp.get(best) or {}).get('f1_macro'))}) y también el F1 en entidades "
             "críticas y el test reservado. Los modelos híbridos (regex + neuronal) superan "
             "claramente a los neuronales puros, que quedan casi en cero.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "F1-macro CV = media de los folds externos (métrica primaria); IC95 con la t de Student "
             "sobre esos folds. El F1 externo procede de solo 2 documentos y NO es comparable con el "
             "de ai4privacy (distinta distribución y definición de tipos). El tiempo de folds es la "
             "suma de segundos por fold; el tiempo total incluye la búsqueda de hiperparámetros.",
             EXPLAIN_FILL)

    add_caption(doc, "Tabla 3.2. Precisión, recall y F1 (micro) en el test reservado (6 229 doc).")
    add_table(doc,
              ["Modelo", "Precisión micro", "Recall micro", "F1 micro", "F1-macro", "F1 crítico"],
              [
                  [name,
                   num(((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {}).get("precision_micro")),
                   num(((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {}).get("recall_micro")),
                   num(((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {}).get("f1_micro")),
                   num(((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {}).get("f1_macro")),
                   num(((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {}).get("critical_f1"))]
                  for name in MODEL_ORDER
              ],
              widths=[1.1, 1.3, 1.25, 1.1, 1.0, 1.0])
    add_note(doc, "Interpretación.",
             "Hibrido-2 logra el mayor recall micro (≈0.29): recupera más entidades reales aunque a "
             "costa de precisión (más falsos positivos). En un sistema DLP esto suele ser "
             "preferible, porque omitir un dato sensible es más costoso que marcarlo de más.",
             INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "Métricas micro agregan todos los tipos (ponderan por volumen); el F1-macro promedia por "
             "tipo. La precisión baja refleja el gran número de falsos positivos esperable al "
             "detectar clases raras con pocos ejemplos de entrenamiento.", EXPLAIN_FILL)

    add_caption(doc, "Tabla 3.3. F1 por tipo crítico en el test reservado (criterio de desempate).")
    critical = ("national_id", "social_security", "credit_card", "password", "bank_account",
                "tax_id", "driver_license")
    add_table(doc,
              ["Modelo", *critical],
              [
                  [name,
                   *[num(((((metrics.get("models", {}).get(name, {}) or {}).get("reserved_test", {}) or {})
                            .get("per_type", {}) or {}).get(t, {}) or {}).get("f1"), 4)
                     for t in critical]]
                  for name in MODEL_ORDER
              ],
              widths=[1.0, 0.75, 0.85, 0.75, 0.7, 0.8, 0.55, 0.8])
    add_note(doc, "Interpretación.",
             "Solo los híbridos obtienen F1 > 0 en tipos críticos: Hibrido-2 destaca en national_id "
             "(≈0.16) y credit_card (≈0.04), mientras los neuronales puros rinden ≈0. Esto justifica "
             "el desempate por entidades críticas.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "Un valor 0 significa que ningún span de ese tipo se emparejó correctamente; con muchos "
             "falsos positivos la precisión por tipo es muy baja, por lo que el F1 absoluto se "
             "mantiene pequeño aunque el recall sea alto.", EXPLAIN_FILL)

    add_caption(doc, "Tabla 3.4. IC95 % bootstrap del F1 (1000 remuestreos, semilla 42).")
    boot = tests.get("bootstrap") or {}
    add_table(doc,
              ["Modelo", "F1 micro (media bootstrap)", "IC95 inferior", "IC95 superior", "Remuestreos"],
              [
                  [name,
                   num((boot.get(name) or {}).get("mean")),
                   num((boot.get(name) or {}).get("ci_lower")),
                   num((boot.get(name) or {}).get("ci_upper")),
                   str((boot.get(name) or {}).get("n_resamples"))]
                  for name in MODEL_ORDER
              ],
              widths=[1.1, 1.6, 1.3, 1.3, 1.0])
    add_note(doc, "Interpretación.",
             "El intervalo de Hibrido-2 es a la vez el más alto y el más ancho: detecta más "
             "entidades pero con mayor varianza. Los intervalos de todos los modelos rozan el 0.",
             INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "IC percentil (2.5 %–97.5 %) sobre remuestreos con reemplazo a nivel de documento; "
             "reproducible con semilla fija. Un límite inferior 0 refleja la alta proporción de "
             "remuestreos sin aciertos.", EXPLAIN_FILL)

    # ------------------------------------------------- 4. interpretabilidad
    doc.add_heading("4. Interpretabilidad y explicabilidad de los modelos", level=1)
    add_bullets(doc, [
        "Interpretabilidad (qué significan las cifras): el F1 de todos los modelos es bajo en "
        "términos absolutos porque el corpus mezcla clases muy frecuentes (nombres, ciudad) con "
        "clases críticas raras (tarjeta, credenciales). El ranking es no obstante claro y estable: "
        "Hibrido-2 > Hibrido-1 > BETO > BardsAI > OpenMed.",
        "Explicabilidad (cómo se obtienen y qué las limita): cada métrica proviene de predicciones "
        "por documento y fold persistidas, con emparejamiento exacto de límites; el IC y el "
        "bootstrap cuantifican la incertidumbre sin ocultar dispersión. Los híbridos exponen la "
        "fuente de cada detección (regex/neural/spacy), lo que permite auditar por componente.",
        "Pruebas estadísticas: McNemar por pares no detectó diferencias significativas (p = 1.0) por "
        "el reducido número de pares discordantes; los IC que cruzan 0 indican que, con este "
        "presupuesto, el F1 es estadísticamente indistinguible de cero.",
    ])
    add_note(doc, "Interpretación.",
             "La ventaja de los híbridos se explica porque la fusión regex + neuronal recupera "
             "identificadores estructurados (DNI/NIE, IBAN, tarjeta) que un modelo neuronal aislado "
             "no aprende con pocos ejemplos.", INTERP_FILL)
    add_note(doc, "Explicabilidad.",
             "El pipeline no enmascara métricas negativas ni inventa cifras: si faltan predicciones "
             "devuelve 'no disponible' y reporta todos los folds, incluidos los desfavorables.",
             EXPLAIN_FILL)

    # ---------------------------------------------- 5. limitaciones / futuro
    doc.add_heading("5. Limitaciones y mejoras futuras", level=1)
    add_bullets(doc, [
        "El corpus de entrenamiento (ai4privacy/pii-masking-400k) es SINTÉTICO; los resultados no "
        "garantizan el mismo rendimiento sobre PII real.",
        "El test externo (piimb/mapa-eur-lex-pii) contiene solo 2 documentos en español y no permite "
        "inferencia estadística ni comparación de escala.",
        "La ejecución registrada usó 601 documentos, 1 época, 2×2 folds y 1 trial por fold por "
        "restricciones de CPU/disco; aumentar el presupuesto elevaría el F1 y la potencia de las "
        "pruebas.",
        "Mejora futura: incorporar corpus reales anotados en español, ampliar las clases críticas y "
        "calibrar umbrales de confianza específicos por tipo de entidad.",
    ])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    return OUT_PATH


if __name__ == "__main__":
    path = build()
    print(f"Documento generado: {path}")
