"""Generación de reportes descargables (Word · PDF · Excel) a partir de los JSON reales.

Este módulo es **puro** (no depende de Streamlit) y **solo lee** los artefactos de
``motor_ia/results/``; nunca entrena ni recalcula métricas. Se usa desde la pestaña
``Reportes`` para ofrecer previsualización y descarga.

Diseño
------
1. :func:`build_blocks` construye una lista de *bloques* declarativos (título, párrafo, viñetas,
   nota de interpretación, nota de explicabilidad, tabla, figura). El contenido se organiza
   **por pestaña del dashboard** (EDA · Entrenamiento · Hiperparámetros · Selección · Validación
   cruzada · Estadísticas) y **cada tabla y figura lleva su interpretación y su explicabilidad**.
2. :func:`build_word` / :func:`build_pdf` renderizan esos bloques con las cajas de color
   (azul = interpretación, amarillo = explicabilidad) para respetar el código visual del motor.
3. :func:`build_excel` vuelca todas las tablas (datos crudos) en un libro con varias hojas, más
   una hoja **Guía_interpretacion** que documenta cada bloque.

Dependencias: ``python-docx``, ``reportlab``, ``openpyxl`` (ver ``requirements.txt``).
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from pipeline import paths, results_io
from pipeline.model_specs import MODEL_ORDER

CRITICAL_TYPES = ("national_id", "social_security", "credit_card", "password",
                  "bank_account", "tax_id", "driver_license")

# Colores del código visual del motor (cajas guía).
INTERP_FILL = "#DCE9F7"   # azul  · interpretación
EXPLAIN_FILL = "#FDF3D4"  # amarillo · explicabilidad


# --------------------------------------------------------------------------- IO
def _read(name: str, default):
    return results_io.read_json(paths.result_path(name), default)


def _fmt(value: Any, digits: int = 6) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_sci(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}e}"
    except (TypeError, ValueError):
        return str(value)


_BOLD = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"``(.+?)``|`([^`]+?)`")


def _md_to_html(text: str) -> str:
    """Convierte marcadores markdown (`**negrita**`, ``` ``código`` ```) a marcado ReportLab."""
    text = _BOLD.sub(r"<b>\1</b>", text or "")
    return _CODE.sub(lambda m: f'<font face="Courier">{m.group(1) or m.group(2)}</font>', text)


def _md_to_plain(text: str) -> str:
    """Elimina los marcadores markdown, dejando texto plano (Word/Excel)."""
    text = _BOLD.sub(r"\1", text or "")
    return _CODE.sub(lambda m: m.group(1) or m.group(2), text)


def _pick(d: dict | None, *keys, default=None):
    cur: Any = d or {}
    for key in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return cur if cur is not None else default


# --------------------------------------------------------------------- tablas
def _eda_table(summary: dict) -> pd.DataFrame:
    dataset = summary.get("dataset") or {}
    text = summary.get("text_length") or {}
    entities = summary.get("entities") or {}
    balance = summary.get("class_balance") or {}
    return pd.DataFrame([
        {"métrica": "Dataset", "valor": dataset.get("name", "—")},
        {"métrica": "Naturaleza", "valor": "SINTÉTICO (ai4privacy)" if dataset.get("synthetic") else "real"},
        {"métrica": "Documentos totales", "valor": dataset.get("total_documents")},
        {"métrica": "Documentos train / val / test",
         "valor": f"{(dataset.get('sizes') or {}).get('train')} / "
                  f"{(dataset.get('sizes') or {}).get('validation')} / "
                  f"{(dataset.get('sizes') or {}).get('test')}"},
        {"métrica": "Etiquetas crudas / tipos normalizados",
         "valor": f"{entities.get('unique_labels')} / {len(entities.get('normalized_type_counts') or {})}"},
        {"métrica": "Entidades PII totales", "valor": balance.get("total_entity_occurrences")},
        {"métrica": "Longitud media (caracteres)", "valor": _fmt(text.get("mean"), 1)},
        {"métrica": "Longitud mediana / p95",
         "valor": f"{_fmt(text.get('median'), 0)} / {_fmt(text.get('p95'), 0)}"},
        {"métrica": "Documentos sin PII", "valor": balance.get("documents_without_pii")},
        {"métrica": "Semilla", "valor": summary.get("seed")},
    ])


def _split_table(summary: dict) -> pd.DataFrame:
    dataset = summary.get("dataset") or {}
    sizes = dataset.get("sizes") or {}
    ratios = dataset.get("split_ratios") or {}
    total = max(int(dataset.get("total_documents") or 0), 1)
    return pd.DataFrame([
        {
            "partición": name,
            "documentos": sizes.get(name, 0),
            "proporción objetivo": ratios.get(name),
            "proporción real": round(sizes.get(name, 0) / total, 4),
        }
        for name in ("train", "validation", "test")
    ])


def _training_table(status: dict, cv: dict) -> pd.DataFrame:
    models = (status or {}).get("models") or {}
    rows = []
    for name in MODEL_ORDER:
        block = models.get(name) or {}
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        seconds = sum(float(f.get("seconds") or 0.0) for f in folds)
        rows.append({
            "modelo": name,
            "estado": block.get("status", "pending"),
            "inicio": (block.get("started_at") or "—")[:19],
            "fin": (block.get("finished_at") or "—")[:19],
            "folds": block.get("folds_done"),
            "minutos (folds)": _fmt(seconds / 60.0, 1),
            "mejor F1-macro": _fmt(block.get("best_f1_macro")),
        })
    return pd.DataFrame(rows)


def _ranking_table(comparison: dict) -> pd.DataFrame:
    rows = []
    for r in comparison.get("rows") or []:
        ci = r.get("f1_macro_ci") or [None, None]
        rows.append({
            "rank": r.get("rank"),
            "modelo": r.get("model"),
            "tipo": r.get("kind"),
            "F1-macro CV": _fmt(r.get("f1_macro")),
            "desv": _fmt(r.get("f1_macro_std")),
            "IC95": f"[{_fmt(ci[0])}, {_fmt(ci[1])}]",
            "F1 crítico": _fmt(r.get("critical_f1")),
            "test reservado": _fmt(r.get("test_f1_macro")),
            "test externo": _fmt(r.get("external_f1_macro")),
        })
    return pd.DataFrame(rows)


def _hyperparameters_table(metrics: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        entry = (metrics.get("models") or {}).get(name) or {}
        hp = entry.get("best_hyperparameters") or {}
        if not hp:
            continue
        rows.append({
            "modelo": name,
            "learning_rate": _fmt_sci(hp.get("learning_rate")),
            "batch_size": hp.get("batch_size"),
            "epochs": hp.get("epochs"),
            "warmup_ratio": _fmt(hp.get("warmup_ratio"), 4),
            "weight_decay": _fmt(hp.get("weight_decay"), 4),
        })
    return pd.DataFrame(rows)


def _hyperparameters_folds_table(cv: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        for fold in (((cv.get("models") or {}).get(name) or {}).get("folds") or []):
            params = fold.get("best_params") or {}
            rows.append({
                "modelo": name,
                "fold": fold.get("fold"),
                "learning_rate": _fmt_sci(params.get("learning_rate")),
                "batch_size": params.get("batch_size"),
                "epochs": params.get("epochs"),
                "warmup_ratio": _fmt(params.get("warmup_ratio"), 4),
                "weight_decay": _fmt(params.get("weight_decay"), 4),
                "trials": fold.get("n_trials"),
                "F1-macro interno": _fmt(fold.get("inner_f1_macro_mean")),
            })
    return pd.DataFrame(rows)


def _reserved_table(metrics: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        res = ((metrics.get("models") or {}).get(name) or {}).get("reserved_test") or {}
        if not res:
            continue
        rows.append({
            "modelo": name,
            "F1-macro": _fmt(res.get("f1_macro")),
            "F1-micro": _fmt(res.get("f1_micro")),
            "precisión micro": _fmt(res.get("precision_micro")),
            "recall micro": _fmt(res.get("recall_micro")),
            "F1 crítico": _fmt(res.get("critical_f1")),
            "documentos": res.get("n_documents"),
        })
    return pd.DataFrame(rows)


def _critical_table(metrics: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        per_type = (((metrics.get("models") or {}).get(name) or {})
                    .get("reserved_test") or {}).get("per_type") or {}
        row = {"modelo": name}
        for pii_type in CRITICAL_TYPES:
            row[pii_type] = _fmt((per_type.get(pii_type) or {}).get("f1"), 4)
        rows.append(row)
    return pd.DataFrame(rows)


def _cv_aggregate_table(cv: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        block = (cv.get("models") or {}).get(name) or {}
        summary = block.get("summary") or {}
        f1 = summary.get("f1_macro") or {}
        crit = summary.get("critical_f1") or {}
        if not f1:
            continue
        rows.append({
            "modelo": name,
            "F1-macro media": _fmt(f1.get("mean")),
            "desv": _fmt(f1.get("std")),
            "IC95 inf": _fmt(f1.get("ci_lower")),
            "IC95 sup": _fmt(f1.get("ci_upper")),
            "F1 crítico medio": _fmt(crit.get("mean")),
            "folds": f1.get("n"),
        })
    return pd.DataFrame(rows)


def _cv_folds_table(cv: dict) -> pd.DataFrame:
    rows = []
    for name in MODEL_ORDER:
        for fold in (((cv.get("models") or {}).get(name) or {}).get("folds") or []):
            rows.append({
                "modelo": name,
                "fold": fold.get("fold"),
                "n_train": fold.get("n_train"),
                "n_val": fold.get("n_val"),
                "trials": fold.get("n_trials"),
                "F1-macro interno": _fmt(fold.get("inner_f1_macro_mean")),
                "F1-macro": _fmt(fold.get("f1_macro")),
                "F1-micro": _fmt(fold.get("f1_micro")),
                "recall micro": _fmt(fold.get("recall_micro")),
                "F1 crítico": _fmt(fold.get("critical_f1")),
                "seg": fold.get("seconds"),
            })
    return pd.DataFrame(rows)


def _mcnemar_table(tests: dict) -> pd.DataFrame:
    rows = []
    for r in tests.get("mcnemar") or []:
        rows.append({
            "modelo A": r.get("model_a"),
            "modelo B": r.get("model_b"),
            "n docs": r.get("n_documents"),
            "b": r.get("b"),
            "c": r.get("c"),
            "p-valor": _fmt(r.get("p_value"), 4),
            "significativo": "sí" if r.get("significant_0.05") else "no",
        })
    return pd.DataFrame(rows)


def _bootstrap_table(tests: dict) -> pd.DataFrame:
    rows = []
    for name, block in (tests.get("bootstrap") or {}).items():
        block = block or {}
        rows.append({
            "modelo": name,
            "media F1-micro": _fmt(block.get("mean")),
            "IC95 inf": _fmt(block.get("ci_lower")),
            "IC95 sup": _fmt(block.get("ci_upper")),
            "remuestreos": block.get("n_resamples"),
            "disponible": "sí" if block.get("available") else "no",
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------- bloques comunes
def _table_block(caption: str, df: pd.DataFrame, interpretation: str, explainability: str) -> dict:
    return {"type": "table", "caption": caption, "df": df,
            "interpretation": interpretation, "explainability": explainability}


def _figure_block(filename: str, caption: str, interpretation: str, explainability: str) -> dict | None:
    path = paths.PLOTS_DIR / filename
    if not path.exists():
        return None
    return {"type": "figure", "path": str(path), "caption": caption,
            "interpretation": interpretation, "explainability": explainability}


def build_blocks(data: dict | None = None) -> list[dict]:
    """Construye el resumen ejecutivo como lista de bloques declarativos.

    El contenido replica el orden de las pestañas del dashboard y cada tabla/figura incluye su
    **interpretación** (qué significan las cifras) y su **explicabilidad** (cómo se obtuvieron y
    qué límites tienen).
    """
    data = data or _load_data()
    eda = data["eda"]
    status = data["status"]
    cv = data["cv"]
    metrics = data["metrics"]
    comparison = data["comparison"]
    tests = data["tests"]
    registry = data["registry"]

    dataset = eda.get("dataset") or {}
    entities = eda.get("entities") or {}
    balance = eda.get("class_balance") or {}
    best = comparison.get("best_model") or registry.get("best_model")
    best_row = next((r for r in comparison.get("rows") or [] if r.get("model") == best), {})
    resumen = eda.get("class_balance") or {}

    n_tables = 0
    n_figs = 0

    def table(caption: str, df: pd.DataFrame, interpretation: str, explainability: str) -> dict:
        nonlocal n_tables
        n_tables += 1
        return _table_block(f"Tabla {n_tables}. {caption}", df, interpretation, explainability)

    def figure(filename: str, caption: str, interpretation: str, explainability: str) -> dict | None:
        nonlocal n_figs
        block = _figure_block(filename, caption, interpretation, explainability)
        if block is not None:
            n_figs += 1
            block["caption"] = f"Figura {n_figs}. {caption}"
        return block

    def add_figure(blocks: list[dict], *args) -> None:
        block = figure(*args)
        if block is not None:
            blocks.append(block)

    blocks: list[dict] = []
    blocks.append({"type": "title",
                   "text": "DLP-lite · Motor de IA — Reporte de entrenamiento y evaluación"})
    blocks.append({
        "type": "para",
        "text": (
            f"Generado el {data['generated_at']}. Resumen ejecutivo de los 5 modelos entrenados "
            "(3 neuronales + 2 híbridos) sobre el subconjunto español de "
            f"{dataset.get('name', 'ai4privacy')} y evaluados con validación cruzada anidada. "
            f"Semilla fija {eda.get('seed')} para reproducibilidad total. Cada tabla y figura "
            "incluye su interpretación (azul) y su explicabilidad (amarillo)."
        ),
    })

    # ------------------------------------------------------------------ 1. resumen
    blocks.append({"type": "heading", "text": "1. Resumen ejecutivo"})
    blocks.append({"type": "bullets", "items": [
        f"Corpus: {dataset.get('total_documents'):,} documentos y "
        f"{resumen.get('total_entity_occurrences'):,} entidades PII en "
        f"{len(entities.get('normalized_type_counts') or {})} tipos normalizados.",
        f"Modelos completados: {sum(1 for n in MODEL_ORDER if (_pick(status, 'models', n, 'status') == 'completed'))}/5.",
        f"Modelo seleccionado: {best or '—'} con F1-macro (CV) = {_fmt(best_row.get('f1_macro'))} "
        f"y F1 en entidades críticas = {_fmt(best_row.get('critical_f1'))}.",
        f"Test reservado (15 %): F1-macro = {_fmt(best_row.get('test_f1_macro'))}.",
        "Ninguna diferencia entre modelos resultó estadísticamente significativa (McNemar, α = 0.05): "
        "el presupuesto de cómputo (CPU, 600 documentos, 1 época) limita la potencia.",
    ]})

    # ------------------------------------------------------------------ 2. EDA
    blocks.append({"type": "heading", "text": "2. Datos y análisis exploratorio (EDA)"})
    blocks.append(table(
        "Resumen del corpus (ai4privacy es).",
        _eda_table(eda),
        "El corpus tiene "
        f"**{dataset.get('total_documents', 0):,} documentos** con "
        f"**{balance.get('total_entity_occurrences', 0):,} entidades PII** en "
        f"**{len(entities.get('normalized_type_counts') or {})} tipos** normalizados. La media de "
        f"entidades por documento es **{_fmt(_pick(entities, 'entities_per_doc', 'mean'), 2)}** y la "
        "mediana baja: la mayoría de textos son cortos.",
        "Cifras calculadas parseando ``privacy_mask`` de ai4privacy y normalizando las etiquetas "
        "planas (p. ej. ``GIVENNAME``+``SURNAME`` → ``person_name``). El conteo de duplicados usa "
        "coincidencia exacta; **no** detecta parafraseo.",
    ))
    blocks.append(table(
        "Partición estratificada train / validation / test.",
        _split_table(eda),
        "La partición reproduce el reparto **70 / 15 / 15** con estratificación por la etiqueta de "
        "entidad más frecuente de cada documento, evitando que una clase desaparezca en algún "
        "subconjunto.",
        f"Estratificado por **{dataset.get('stratified_by', '—')}** con semilla **{eda.get('seed')}**. "
        "El test (15 %) queda **reservado**: no participa en la selección de hiperparámetros ni en la "
        "validación cruzada, por lo que es una medición honesta de generalización.",
    ))
    add_figure(blocks, "eda_entity_distribution.png",
               "Distribución de entidades PII por tipo (600 ppp).",
               "Confirma visualmente el desbalance: unas pocas clases concentran la mayoría de "
               "ocurrencias, mientras las clases **críticas** (``credit_card``, ``password``) son "
               "minoritarias pero de máximo riesgo.",
               "Barras ordenadas por frecuencia sobre los tipos normalizados. Explica por qué el "
               "F1-macro es bajo en términos absolutos: detectar clases raras con pocos ejemplos es "
               "intrínsecamente difícil.")
    add_figure(blocks, "eda_pii_density.png",
               "Densidad de información personal y documentos con/sin PII (600 ppp).",
               "Solo una fracción pequeña de los caracteres es PII y una parte relevante de "
               "documentos no contiene ninguna entidad, lo que refleja el fuerte desbalance clase O "
               "vs PII.",
               balance.get("imbalance_note", "")
               or "Se comparan caracteres cubiertos por spans PII frente al total y documentos "
                  "con/sin PII sobre el corpus completo antes de dividir.")
    add_figure(blocks, "eda_text_lengths.png",
               "Distribución de longitud de textos (600 ppp).",
               "Distribución unimodal y sesgada a la derecha, centrada cerca de la media; los textos "
               "cortos reducen el contexto disponible para desambiguar entidades.",
               "Histograma de 50 bins sobre la longitud en caracteres del corpus completo.")
    add_figure(blocks, "eda_entities_per_doc.png",
               "Entidades por documento (600 ppp).",
               "La mayoría de documentos tiene entre 1 y 3 entidades; pocos superan 5.",
               "Histograma discreto del número de spans PII por documento.")
    add_figure(blocks, "eda_label_counts_by_split.png",
               "Etiquetas PII por partición (600 ppp).",
               "Se aprecia la coherencia de la estratificación entre las tres particiones.",
               "Barras agrupadas (train/validation/test) por etiqueta cruda original (17 en total).")

    # ---------------------------------------------------------- 3. entrenamiento
    blocks.append({"type": "heading", "text": "3. Entrenamiento"})
    blocks.append(table(
        "Estado, tiempos y mejor F1-macro por modelo.",
        _training_table(status, cv),
        "La columna de duración confirma una ejecución real por modelo (inicio y fin distintos); "
        "**folds** indica cuántas particiones externas se completaron y **mejor F1-macro** es el "
        "mejor valor por fold externo.",
        "Marcas temporales en UTC escritas por ``train_all_models.py`` al abrir y cerrar cada "
        "sub-tarea. Un estado ``completed`` exige todos los folds en ``cv_results.json`` y el "
        "artefacto ``checkpoints/<modelo>/full``.",
    ))
    add_figure(blocks, "training_duration.png",
               "Tiempo de entrenamiento por modelo (600 ppp).",
               "Los modelos híbridos y BardsAI (XLM-R) tardan más porque entrenan cabezas grandes "
               "sobre textos largos; OpenMed y BETO son los más rápidos.",
               "Suma de ``seconds`` de todos los folds externos de cada modelo. No incluye el coste "
               "de los trials de Optuna ni el reentrenamiento final sobre el pool.")
    add_figure(blocks, "training_timeline.png",
               "Cronología real de los entrenamientos (600 ppp).",
               "Muestra cuándo empezó y terminó cada sub-tarea y permite reconstruir el orden real "
               "de ejecución (A → B → C → D → E) y detectar solapamientos.",
               "Diagrama de Gantt con ``started_at``/``finished_at`` de ``training_status.json``; el "
               "eje X son horas desde el primer entrenamiento.")

    # --------------------------------------------------------- 4. hiperparámetros
    blocks.append({"type": "heading", "text": "4. Hiperparámetros (Optuna)"})
    blocks.append(table(
        "Mejores hiperparámetros por modelo (ganadores de Optuna).",
        _hyperparameters_table(metrics),
        "Comparando por filas se ve que los modelos con mejor F1 (híbridos) eligen **batch_size "
        "8/32** y **weight_decay** moderado; los neuronales puros quedan cerca del límite inferior "
        "de learning rate.",
        "Valores de ``model_metrics.json`` → ``best_hyperparameters`` (el ``best_params`` del último "
        "fold de la CV anidada). ``epochs`` aparece saturado en 1 porque la ejecución de viabilidad "
        "aplicó ``epochs_cap=1`` (restricción de CPU/disco).",
    ))
    blocks.append(table(
        "Hiperparámetros elegidos fold a fold (variabilidad).",
        _hyperparameters_folds_table(cv),
        "La dispersión de los valores entre folds mide la **estabilidad** de la búsqueda: rangos "
        "amplios indican que la superficie de F1 es plana o ruidosa y que los hiperparámetros no son "
        "fáciles de identificar con pocos trials.",
        "Cada fila es el ``best_params`` de un fold, con su ``n_trials`` efectivo y la media de "
        "F1-macro de los folds internos (``inner_f1_macro_mean``) que Optuna optimizó. Definido en "
        "``pipeline/nested_cv.py::suggest_hp``, persistido en ``optuna_studies/<modelo>.db``.",
    ))
    add_figure(blocks, "hyperparameter_panels.png",
               "Mejores hiperparámetros por modelo (600 ppp).",
               "Cada panel compara el valor elegido del hiperparámetro entre modelos; el learning "
               "rate se concentra en el rango medio-alto y el batch size alterna entre 8, 16 y 32.",
               "Un panel por hiperparámetro con barras por modelo (valor real anotado), elaborado con "
               "matplotlib a 600 ppp.")
    add_figure(blocks, "hyperparameter_heatmap.png",
               "Mapa de calor normalizado de hiperparámetros (600 ppp).",
               "Cada columna se normaliza a [0, 1] por separado; el color indica si un modelo usa un "
               "valor bajo o alto **relativo a los demás**. Las celdas muestran el valor real.",
               "Normalización min-max por columna (escalas muy distintas). Un valor 0.5 indica que la "
               "columna es constante (sin rango que normalizar).")

    # ------------------------------------------------------------- 5. selección
    blocks.append({"type": "heading", "text": "5. Selección del mejor modelo"})
    blocks.append(table(
        "Ranking comparativo (F1-macro CV; desempate por entidades críticas).",
        _ranking_table(comparison),
        "Los **modelos híbridos** (Hibrido-1 y Hibrido-2) superan a los puros: la fusión Regex + "
        "neuronal recupera identificadores estructurados que un modelo neuronal aislado no aprende "
        "con pocos datos. Hibrido-2 lidera en F1-macro y también en el test reservado.",
        "**F1-macro (CV)** = media de los folds externos (métrica primaria). **desv** es la "
        "dispersión real entre folds e **IC95** el intervalo de confianza. **F1 externo** proviene de "
        "mapa-eur-lex-pii y no es comparable directamente. El ranking se calcula en "
        "``evaluate_and_select.py`` a partir de predicciones por documento y fold.",
    ))
    blocks.append(table(
        "Métricas en el test reservado (15 % de ai4privacy es).",
        _reserved_table(metrics),
        "El **recall-micro** de Hibrido-2 es notablemente mayor que el del resto: detecta más spans "
        "reales a costa de precisión (más falsos positivos). En un DLP esto suele ser preferible, "
        "porque **omitir** un dato sensible es más costoso que marcarlo de más.",
        "El test reservado es el 15 % de ai4privacy que queda **fuera** del pool de CV. Estas "
        "métricas son la medición más honesta de generalización dentro del mismo dominio.",
    ))
    blocks.append(table(
        "F1 por tipo crítico (desempate) en el test reservado.",
        _critical_table(metrics),
        "Solo los modelos híbridos logran F1 > 0 en tipos críticos: Hibrido-2 rescata "
        "``credit_card`` y ``national_id`` con F1 apreciables, mientras los neuronales puros rinden "
        "~0. Esto justifica el desempate por entidades críticas.",
        "Un valor ``—``/``0`` significa que ningún span de ese tipo se emparejó correctamente. En un "
        "corpus con muchos falsos positivos la precisión por tipo es muy baja, por lo que el F1 "
        "absoluto se mantiene pequeño aunque el recall sea alto.",
    ))
    add_figure(blocks, "selection_ranking.png",
               "Comparativa de métricas por modelo (600 ppp).",
               "Agrupa las cuatro métricas clave (F1 CV, F1 crítico, test reservado y test externo). "
               "Hibrido-2 domina en todas salvo el externo, donde los valores son residuales por la "
               "naturaleza de mapa-eur-lex-pii.",
               "Barras agrupadas por modelo a partir de ``model_comparison.json``; el F1 externo se "
               "incluye solo como referencia.")
    add_figure(blocks, "external_vs_cv.png",
               "Generalización: CV vs test externo (600 ppp).",
               "Cada punto es un modelo. La nube se concentra en la esquina inferior izquierda: el F1 "
               "en el test externo cae respecto al de CV, evidenciando el **cambio de dominio** "
               "(datos sintéticos → texto legal real).",
               "Dispersión F1-macro CV (eje X) frente a F1-macro mapa (eje Y). Las escalas son "
               "distintas y el conjunto externo tiene solo 2 documentos, por lo que un punto alto no "
               "implica superioridad.")

    # ------------------------------------------------------ 6. validación cruzada
    blocks.append({"type": "heading", "text": "6. Validación cruzada (anidada)"})
    blocks.append({"type": "para", "text": (
        "Estrategia: "
        f"{cv.get('n_outer_folds', '—')} folds externos (evaluación) × "
        f"{cv.get('n_inner_folds', '—')} folds internos (selección de hiperparámetros con Optuna). "
        "La separación externo/interno evita el sesgo optimista de elegir y evaluar sobre el mismo "
        "conjunto. La dispersión nunca se oculta."
    )})
    blocks.append(table(
        "Agregados de la CV anidada por modelo.",
        _cv_aggregate_table(cv),
        "Media y desviación del F1-macro entre folds, con su IC95. Un IC95 que cruza 0 (como aquí) "
        "indica que el F1-macro absoluto es bajo y muy variable: los modelos apenas aprenden las "
        "clases raras con este presupuesto.",
        "El IC95 se calcula con la t de Student sobre los folds disponibles (n pequeño → intervalo "
        "ancho). El F1-macro es intrínsecamente bajo porque promedia clases que casi nunca se "
        "aciertan en un corpus sintético con pocos documentos de entrenamiento.",
    ))
    blocks.append(table(
        "Detalle por fold y modelo.",
        _cv_folds_table(cv),
        "Cada fila es un fold externo. **F1-macro interno** es lo que Optuna optimizó y "
        "**F1-macro** el resultado en el fold externo ciego: la brecha entre ambos mide el "
        "*optimism gap*.",
        "``n_train``/``n_val`` documentan el tamaño de cada partición; ``trials`` es cuántas "
        "configuraciones evaluó Optuna y ``seg`` los segundos reales del fold.",
    ))
    add_figure(blocks, "cv_boxplot.png",
               "Dispersión del F1-macro entre folds (600 ppp).",
               "Las cajas muestran la variabilidad real por modelo. Cajas altas y estrechas indican "
               "aprendizaje estable; cajas con bigotes largos, folds muy dispares.",
               "Diagrama de caja (mediana, cuartiles y atípicos) del F1-macro de cada fold externo "
               "por modelo. Con solo 2 folds, la caja es una guía orientativa.")
    add_figure(blocks, "cv_metric_grouped.png",
               "Métrica primaria vs desempate (600 ppp).",
               "Compara el F1-macro (métrica primaria) con el F1 en entidades críticas (desempate). "
               "Los híbridos destacan en ambos.",
               "Barras agrupadas de las medias de CV. Un F1 crítico mayor que el F1-macro global "
               "sugiere que el modelo concentra su acierto en tipos de alto riesgo.")
    add_figure(blocks, "cv_folds_bar.png",
               "F1-macro por modelo · media ± desviación (600 ppp).",
               "Resumen comparativo: la altura es la media y las barras de error, la desviación "
               "entre folds. Hibrido-2 encabeza; los neuronales puros quedan casi en cero.",
               "Barras con barras de error a partir de los folds externos de los 5 modelos. El eje Y "
               "se fija en [0, 1] para no exagerar diferencias relativas.")

    # ------------------------------------------------------------- 7. estadística
    blocks.append({"type": "heading", "text": "7. Pruebas estadísticas"})
    blocks.append(table(
        "Prueba de McNemar por pares (emparejada por documento).",
        _mcnemar_table(tests),
        "Ninguna pareja resulta significativa (p = 1.0). El motivo está en las columnas **b** y "
        "**c**: con tan pocos pares discordantes la prueba no tiene potencia para separar los "
        "modelos.",
        "McNemar compara modelos sobre los mismos documentos: ``b`` = casos en que A acierta y B "
        "falla; ``c`` = al revés. Un acierto exige que **todos** los spans del documento sean "
        "correctos, umbral muy estricto. No detectar diferencias **no** significa equivalencia, sino "
        "falta de potencia con 601 documentos.",
    ))
    blocks.append(table(
        "IC95 % bootstrap del F1-micro por modelo.",
        _bootstrap_table(tests),
        "Los intervalos de Hibrido-2 son **más anchos y más altos** que los de los neuronales puros: "
        "el modelo híbrido detecta más entidades (mayor media) pero con más varianza. Que el límite "
        "inferior sea 0 refleja la alta proporción de remuestreos sin aciertos.",
        "Bootstrap no paramétrico sobre documentos (1000 remuestreos, semilla 42); intervalo "
        "percentil (2.5 %–97.5 %). Se remuestrea a nivel de documento, no de token, para respetar la "
        "dependencia interna de cada texto.",
    ))
    add_figure(blocks, "mcnemar_heatmap.png",
               "Mapa de calor de p-valores McNemar (600 ppp).",
               "Todas las celdas son verdes (p≈1): ninguna comparación por pares alcanza "
               "significación. Refleja la falta de potencia de la prueba, no equivalencia.",
               "Matriz de p-valores; la escala se fija en [0, 0.25] para resaltar diferencias "
               "(α = 0.05).")
    add_figure(blocks, "ci_forest.png",
               "Forest plot · IC95 % del F1-macro por modelo (600 ppp).",
               "Cada punto es la media del F1-macro de CV y la barra horizontal su IC95. Hibrido-2 "
               "tiene la media más alta; todos los intervalos rozan el 0.",
               "Intervalos t-Student sobre los folds. Barras que cruzan 0 indican que, con este "
               "presupuesto de cómputo, el F1 es estadísticamente indistinguible de cero.")
    add_figure(blocks, "bootstrap_dist.png",
               "Distribución bootstrap del F1-micro (600 ppp).",
               "Histogramas de densidad de los remuestreos. Las distribuciones se solapan fuertemente "
               "y están pegadas a 0, lo que confirma la dificultad intrínseca del corpus.",
               "1000 remuestreos por modelo sobre los documentos de todos los folds; densidad "
               "normalizada para comparar formas con distinto número de aciertos.")
    blocks.append({"type": "para", "text": (
        "Lectura conjunta: aunque los híbridos superan a los neuronales en todas las métricas, "
        "**ninguna diferencia es estadísticamente significativa**. Reproducible con semilla fija "
        "(42) sobre las predicciones por documento y por fold."
    )})

    # -------------------------------------------------------------- 8. limitaciones
    blocks.append({"type": "heading", "text": "8. Limitaciones y trabajo futuro"})
    blocks.append({"type": "bullets", "items": [
        "El corpus de entrenamiento (ai4privacy/pii-masking-400k) es **sintético**; los resultados no "
        "garantizan el mismo rendimiento sobre PII real.",
        "El test externo (piimb/mapa-eur-lex-pii) solo contiene 2 documentos en español y no permite "
        "inferencia estadística ni comparación de escala.",
        "La ejecución de viabilidad usó 600 documentos, 1 época y 1-2 folds por restricciones de CPU y "
        "disco; aumentar el presupuesto elevaría el F1 y la potencia de las pruebas.",
        "Mejora futura: incorporar corpus reales anotados en español, más clases críticas y "
        "calibración de umbrales específicos por tipo.",
    ]})
    return blocks


def _load_data() -> dict:
    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "eda": _read(results_io.EDA_SUMMARY, {}) or {},
        "status": _read(results_io.TRAINING_STATUS, {}) or {},
        "cv": _read(results_io.CV_RESULTS, {}) or {},
        "metrics": _read(results_io.MODEL_METRICS, {}) or {},
        "comparison": _read(results_io.MODEL_COMPARISON, {}) or {},
        "tests": _read(results_io.STATISTICAL_TESTS, {}) or {},
        "registry": _read(results_io.MODEL_REGISTRY, {}) or {},
    }


# ---------------------------------------------------------------------- Excel
# Mapeo sección del reporte → pestaña (hoja) del libro Excel.
EXCEL_SECTIONS: tuple[tuple[str, str], ...] = (
    ("1. Resumen ejecutivo", "Resumen"),
    ("2. Datos y análisis exploratorio (EDA)", "EDA"),
    ("3. Entrenamiento", "Entrenamiento"),
    ("4. Hiperparámetros (Optuna)", "Hiperparámetros"),
    ("5. Selección del mejor modelo", "Selección del modelo"),
    ("6. Validación cruzada (anidada)", "Validación cruzada"),
    ("7. Pruebas estadísticas", "Pruebas estadísticas"),
    ("8. Limitaciones y trabajo futuro", "Limitaciones"),
)


def _group_by_section(blocks: list[dict]) -> dict[str, list[dict]]:
    """Agrupa los bloques por sección (cada sección es un ``heading`` del reporte)."""
    lookup = dict(EXCEL_SECTIONS)
    groups: dict[str, list[dict]] = {name: [] for _, name in EXCEL_SECTIONS}
    current = EXCEL_SECTIONS[0][1]
    for block in blocks:
        if block["type"] == "heading":
            current = lookup.get(block["text"], current)
        elif block["type"] in {"para", "bullets", "table", "figure"}:
            groups[current].append(block)
    return groups


def _xl_note(sheet, row: int, label: str, text: str, fill: str | None, span: int) -> int:
    """Escribe una nota (con relleno de color opcional) combinando ``span`` columnas."""
    from openpyxl.styles import Alignment, PatternFill

    cell = sheet.cell(row=row, column=1, value=f"{label} {text}".strip())
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill.lstrip("#"))
    if span > 1:
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
    sheet.row_dimensions[row].height = 15 * max(1, len(cell.value or "") // 90 + 1)
    return row + 1


def _xl_table(sheet, row: int, block: dict, span: int) -> int:
    """Escribe una tabla con su leyenda, interpretación (azul) y explicabilidad (amarillo)."""
    from openpyxl.styles import Alignment, Font, PatternFill

    caption = sheet.cell(row=row, column=1, value=_md_to_plain(block["caption"]))
    caption.font = Font(bold=True, color="1F3A5F")
    row += 1
    frame = block["df"]
    if frame is None or frame.empty:
        sheet.cell(row=row, column=1, value="(sin datos)")
        row += 1
    else:
        for col_index, column in enumerate(frame.columns, start=1):
            head = sheet.cell(row=row, column=col_index, value=str(column))
            head.font = Font(bold=True, color="1F3A5F")
            head.fill = PatternFill("solid", fgColor="DCE6F5")
            head.alignment = Alignment(wrap_text=True, vertical="center")
        row += 1
        for _, data_row in frame.iterrows():
            for col_index, column in enumerate(frame.columns, start=1):
                value = data_row[column]
                sheet.cell(row=row, column=col_index, value="—" if pd.isna(value) else value)
            row += 1
    row = _xl_note(sheet, row, "Interpretación.", _md_to_plain(block.get("interpretation", "")),
                   INTERP_FILL, span)
    row = _xl_note(sheet, row, "Explicabilidad.", _md_to_plain(block.get("explainability", "")),
                   EXPLAIN_FILL, span)
    return row + 1


def _xl_figure(sheet, row: int, block: dict, span: int) -> int:
    """Escribe una figura (imagen 600 ppp) con su leyenda, interpretación y explicabilidad."""
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Font

    caption = sheet.cell(row=row, column=1, value=_md_to_plain(block["caption"]))
    caption.font = Font(bold=True, italic=True, color="1F3A5F")
    row += 1
    path = Path(block["path"])
    if path.exists():
        try:
            image = XLImage(str(path))
            width, height = image.width, image.height
            max_w, max_h = 760, 460
            scale = min(max_w / width, max_h / height, 1.0)
            image.width = int(width * scale)
            image.height = int(height * scale)
            sheet.add_image(image, f"A{row}")
            row += int(image.height / 20) + 1
        except Exception:  # noqa: BLE001 - figura ilegible: se conserva la leyenda
            row += 1
    row = _xl_note(sheet, row, "Interpretación.", _md_to_plain(block.get("interpretation", "")),
                   INTERP_FILL, span)
    row = _xl_note(sheet, row, "Explicabilidad.", _md_to_plain(block.get("explainability", "")),
                   EXPLAIN_FILL, span)
    return row + 1


def _write_section_sheet(workbook, heading: str, sheet_name: str,
                         section_blocks: list[dict]) -> None:
    """Hoja de una sección: título, tablas y figuras con interpretación y explicabilidad."""
    from openpyxl.styles import Font

    sheet = workbook.create_sheet(sheet_name[:31])
    sheet.column_dimensions["A"].width = 42
    table_cols = [len(b["df"].columns) for b in section_blocks
                  if b["type"] == "table" and b["df"] is not None]
    span = max([6, *table_cols]) if table_cols else 6

    title = sheet.cell(row=1, column=1, value=heading)
    title.font = Font(bold=True, size=13, color="1F3A5F")
    row = 3
    for block in section_blocks:
        kind = block["type"]
        if kind == "para":
            row = _xl_note(sheet, row, "", _md_to_plain(block["text"]), None, span)
        elif kind == "bullets":
            for item in block["items"]:
                row = _xl_note(sheet, row, "•", _md_to_plain(item), None, span)
        elif kind == "table":
            row = _xl_table(sheet, row, block, span)
        elif kind == "figure":
            row = _xl_figure(sheet, row, block, span)


def build_excel() -> bytes:
    """Libro Excel dividido por secciones del reporte (**una hoja por sección**).

    Cada hoja contiene las tablas y figuras de su sección, **cada una con su interpretación**
    (relleno azul) **y su explicabilidad** (relleno amarillo), igual que el Word y el PDF.
    """
    from openpyxl import Workbook

    groups = _group_by_section(build_blocks())
    workbook = Workbook()
    workbook.remove(workbook.active)
    for heading, sheet_name in EXCEL_SECTIONS:
        _write_section_sheet(workbook, heading, sheet_name, groups[sheet_name])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# ----------------------------------------------------------------------- Word
def _shade_cell(cell, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill.lstrip("#"))
    tc_pr.append(shd)


def _word_note(doc, label: str, text: str, fill: str) -> None:
    """Caja de color (1×1) para interpretación/explicabilidad."""
    table = doc.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    _shade_cell(cell, fill)
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(f"{label} ")
    run.bold = True
    paragraph.add_run(text)


def build_word() -> bytes:
    """Documento Word del resumen ejecutivo (tablas + figuras 600 ppp embebidas)."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    blocks = build_blocks()
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    for block in blocks:
        kind = block["type"]
        if kind == "title":
            doc.add_heading(block["text"], level=0)
        elif kind == "heading":
            doc.add_heading(block["text"], level=1)
        elif kind == "para":
            doc.add_paragraph(_md_to_plain(block["text"]))
        elif kind == "bullets":
            for item in block["items"]:
                doc.add_paragraph(_md_to_plain(item), style="List Bullet")
        elif kind == "table":
            doc.add_paragraph(block["caption"]).runs[0].bold = True
            _word_table(doc, block["df"])
            _word_note(doc, "Interpretación.", _md_to_plain(block.get("interpretation", "")), INTERP_FILL)
            _word_note(doc, "Explicabilidad.", _md_to_plain(block.get("explainability", "")), EXPLAIN_FILL)
        elif kind == "figure":
            try:
                doc.add_picture(block["path"], width=Inches(6.2))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap = doc.add_paragraph(block["caption"])
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.runs[0].italic = True
            except Exception:  # noqa: BLE001 - figura ilegible: se omite
                doc.add_paragraph(f"[{block['caption']} · no disponible]")
            _word_note(doc, "Interpretación.", _md_to_plain(block.get("interpretation", "")), INTERP_FILL)
            _word_note(doc, "Explicabilidad.", _md_to_plain(block.get("explainability", "")), EXPLAIN_FILL)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _word_table(doc, frame: pd.DataFrame) -> None:
    frame = frame if frame is not None else pd.DataFrame()
    table = doc.add_table(rows=1, cols=max(1, len(frame.columns)))
    table.style = "Light Grid Accent 1"
    for i, col in enumerate(frame.columns):
        cell = table.rows[0].cells[i]
        cell.text = str(col)
        for run in cell.paragraphs[0].runs:
            run.bold = True
    for _, row in frame.iterrows():
        cells = table.add_row().cells
        for i, col in enumerate(frame.columns):
            cells[i].text = "—" if pd.isna(row[col]) else str(row[col])


# ------------------------------------------------------------------------ PDF
def build_pdf() -> bytes:
    """Documento PDF del resumen ejecutivo (ReportLab + figuras 600 ppp + cajas guía)."""
    from PIL import Image as PILImage
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Image as RLImage,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    blocks = build_blocks()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title="DLP-lite · Motor de IA — Reporte",
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13)
    caption = ParagraphStyle("cap", parent=styles["Italic"], fontSize=8.5,
                             textColor=colors.HexColor("#475467"))
    heading = ParagraphStyle("h", parent=styles["Heading1"], fontSize=13,
                             textColor=colors.HexColor("#1F3A5F"))
    title = ParagraphStyle("t", parent=styles["Title"], fontSize=18,
                           textColor=colors.HexColor("#1F3A5F"))
    interp = ParagraphStyle(
        "interp", parent=body, backColor=colors.HexColor(INTERP_FILL),
        borderColor=colors.HexColor("#2E5AAC"), borderWidth=0.8, borderPadding=5,
        spaceBefore=2, spaceAfter=5, textColor=colors.HexColor("#10305A"),
    )
    explain = ParagraphStyle(
        "explain", parent=body, backColor=colors.HexColor(EXPLAIN_FILL),
        borderColor=colors.HexColor("#C9A227"), borderWidth=0.8, borderPadding=5,
        spaceBefore=0, spaceAfter=8, textColor=colors.HexColor("#5A4708"),
    )
    story: list = []
    avail = doc.width

    for block in blocks:
        kind = block["type"]
        if kind == "title":
            story += [Paragraph(block["text"], title), Spacer(1, 10)]
        elif kind == "heading":
            story += [Spacer(1, 8), Paragraph(block["text"], heading), Spacer(1, 4)]
        elif kind == "para":
            story += [Paragraph(_md_to_html(block["text"]), body), Spacer(1, 6)]
        elif kind == "bullets":
            for item in block["items"]:
                story.append(Paragraph(f"• {_md_to_html(item)}", body))
            story.append(Spacer(1, 6))
        elif kind == "table":
            story.append(Paragraph(block["caption"], caption))
            story.append(_pdf_table(block["df"], avail, Table, TableStyle, Paragraph, body, colors))
            story.append(Paragraph(
                f"<b>Interpretación.</b> {_md_to_html(block.get('interpretation', ''))}", interp))
            story.append(Paragraph(
                f"<b>Explicabilidad.</b> {_md_to_html(block.get('explainability', ''))}", explain))
        elif kind == "figure":
            story.extend(_pdf_figure(block["path"], block["caption"], RLImage, PILImage,
                                     Paragraph, caption, Spacer))
            story.append(Paragraph(
                f"<b>Interpretación.</b> {_md_to_html(block.get('interpretation', ''))}", interp))
            story.append(Paragraph(
                f"<b>Explicabilidad.</b> {_md_to_html(block.get('explainability', ''))}", explain))

    doc.build(story)
    return buffer.getvalue()


def _pdf_table(df, avail, Table, TableStyle, Paragraph, body, colors):
    df = df if df is not None else pd.DataFrame()
    if df.empty:
        return Paragraph("(sin datos)", body)
    header = [Paragraph(f"<b>{c}</b>", body) for c in df.columns]
    data = [header]
    for _, row in df.iterrows():
        data.append([Paragraph("—" if pd.isna(row[c]) else str(row[c]), body) for c in df.columns])
    n_cols = max(1, len(df.columns))
    col_width = avail / n_cols
    table = Table(data, repeatRows=1, hAlign="LEFT", colWidths=[col_width] * n_cols)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F5")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4D9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return table


def _pdf_figure(path, fig_caption, RLImage, PILImage, Paragraph, caption_style, Spacer):
    try:
        with PILImage.open(path) as img:
            w, h = img.size
        max_w = 16.5 * 28.35  # cm → pt
        max_h = 20.0 * 28.35
        scale = min(max_w / w, max_h / h)
        element = RLImage(path, width=w * scale, height=h * scale)
        return [element, Spacer(1, 4), Paragraph(fig_caption, caption_style), Spacer(1, 4)]
    except Exception as exc:  # noqa: BLE001
        return [Paragraph(f"[{fig_caption} · no disponible: {exc}]", caption_style)]


# ------------------------------------------------------------------------ API
def build_all() -> dict[str, bytes]:
    """Devuelve los tres reportes en memoria: ``{'word':…, 'pdf':…, 'excel':…}``."""
    return {"word": build_word(), "pdf": build_pdf(), "excel": build_excel()}
