"""Figuras **interactivas** (Plotly) del motor de IA.

Replica, con ``plotly.graph_objects``, cada figura que :mod:`pipeline.plotting` genera a 600 ppp
con matplotlib. La diferencia es que estas versiones responden al cursor (hover): al pasar por
encima de un punto se muestra el valor exacto, el porcentaje sobre el total y el contexto de cada
elemento, de modo que la pestaña es explorable sin salir del navegador.

La **descarga** sigue siendo el PNG estático a 600 ppp que produce ``plotting.py``; el gráfico
interactivo solo vive en pantalla (no sustituye al artefacto del reporte).

El módulo **solo lee** los JSON reales de ``results/`` y no recalcula ninguna métrica. Si para una
figura no hay datos crudos suficientes (p. ej. ``eda_entities_per_doc`` solo persiste estadísticos),
no se registra builder y la UI cae de forma transparente al PNG estático.
"""
from __future__ import annotations

from typing import Any, Callable

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from pipeline import paths, results_io
from pipeline.model_specs import MODEL_ORDER

# Misma paleta institucional que plotting.py.
PALETTE = ("#2E5AAC", "#3E8E7E", "#B5651D", "#8E44AD", "#C0392B", "#D4A017")

# Estilo común de todos los gráficos (fondo claro, tipografía del dashboard).
_LAYOUT: dict[str, Any] = {
    "template": "plotly_white",
    "colorway": PALETTE,
    "margin": dict(l=10, r=20, t=54, b=10),
    "font": dict(family="Segoe UI, Arial, sans-serif", size=12),
    "hoverlabel": dict(font_size=12),
    "legend": dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
}


def _pct(part: float, whole: float) -> float:
    """Porcentaje de ``part`` sobre ``whole`` (0.0 si el total es 0)."""
    return 100.0 * float(part) / float(whole) if whole else 0.0


# --------------------------------------------------------------------- caché de lectura
def _mtime(path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


@st.cache_data(show_spinner=False)
def _read(name: str, mtime: float) -> Any:  # noqa: ARG001 - mtime sólo invalida la caché
    return results_io.read_json(paths.result_path(name), None)


def _load(name: str) -> Any:
    return _read(name, _mtime(paths.result_path(name)))


# ---------------------------------------------------------------------------- EDA
def eda_entity_distribution(counts: dict[str, int]) -> go.Figure:
    items = sorted(counts.items(), key=lambda kv: kv[1])
    labels = [k for k, _ in items]
    values = [int(v) for _, v in items]
    total = sum(values)
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h",
        marker_color=PALETTE[0],
        text=[f"{v:,}" for v in values], textposition="outside",
        customdata=[[_pct(v, total)] for v in values],
        hovertemplate=("<b>%{y}</b><br>Ocurrencias: %{x:,}"
                       "<br>% del total de entidades: %{customdata[0]:.2f}%<extra></extra>"),
    ))
    fig.update_layout(
        title="Distribución de entidades PII · ai4privacy es",
        xaxis_title="Ocurrencias en el subconjunto español",
        height=max(380, 26 * len(labels) + 130), **_LAYOUT,
    )
    return fig


def eda_label_counts_by_split(counts_by_split: dict[str, dict[str, int]]) -> go.Figure:
    labels = sorted({lab for counts in counts_by_split.values() for lab in (counts or {})})
    splits = [s for s in ("train", "validation", "test") if s in counts_by_split]
    fig = go.Figure()
    for i, split in enumerate(splits):
        counts = counts_by_split.get(split) or {}
        values = [int(counts.get(lab, 0)) for lab in labels]
        total = sum(values) or 1
        fig.add_trace(go.Bar(
            name=split, x=labels, y=values, marker_color=PALETTE[i % len(PALETTE)],
            customdata=[[v, _pct(v, total)] for v in values],
            hovertemplate=("<b>%{x}</b> · " + split + "<br>Ocurrencias: %{y:,}"
                           "<br>% dentro de la partición: %{customdata[1]:.2f}%<extra></extra>"),
        ))
    fig.update_layout(
        barmode="group", title="Etiquetas PII por partición · ai4privacy es",
        xaxis_title="etiqueta cruda", yaxis_title="Ocurrencias", height=540, **_LAYOUT,
    )
    return fig


def eda_text_lengths(histogram: dict) -> go.Figure:
    counts = [int(c) for c in (histogram.get("counts") or [])]
    edges = [float(e) for e in (histogram.get("edges") or [])]
    if len(edges) == len(counts) + 1:
        centers = [(edges[i] + edges[i + 1]) / 2.0 for i in range(len(counts))]
        widths = [edges[i + 1] - edges[i] for i in range(len(counts))]
    else:
        centers = list(range(len(counts)))
        widths = None
    total = sum(counts) or 1
    fig = go.Figure(go.Bar(
        x=centers, y=counts, width=widths, marker_color=PALETTE[1],
        customdata=[[_pct(c, total)] for c in counts],
        hovertemplate=("Longitud ≈ %{x:.0f} caracteres<br>Documentos: %{y:,}"
                       "<br>% del corpus: %{customdata[0]:.2f}%<extra></extra>"),
    ))
    fig.update_layout(
        title="Distribución de longitud de textos · ai4privacy es",
        xaxis_title="Longitud del texto (caracteres)", yaxis_title="Frecuencia",
        bargap=0.02, height=440, **_LAYOUT,
    )
    return fig


def eda_entities_per_doc(histogram: dict) -> go.Figure:
    counts = [int(c) for c in (histogram.get("counts") or [])]
    edges = [int(e) for e in (histogram.get("edges") or [])]
    # bins enteros [k, k+1); la etiqueta es el borde izquierdo.
    labels = [edges[i] for i in range(len(counts))]
    if len(edges) == len(counts) + 1 and labels:
        labels[-1] = f"{labels[-1]}+"  # último bin = "k o más"
    total = sum(counts) or 1
    fig = go.Figure(go.Bar(
        x=labels, y=counts, marker_color=PALETTE[2],
        text=[f"{c:,}" for c in counts], textposition="outside",
        customdata=[[_pct(c, total)] for c in counts],
        hovertemplate=("<b>%{x} entidades/doc</b><br>Documentos: %{y:,}"
                       "<br>% del corpus: %{customdata[0]:.2f}%<extra></extra>"),
    ))
    fig.update_layout(
        title="Densidad de entidades por documento · ai4privacy es",
        xaxis_title="Entidades PII por documento", yaxis_title="Nº de documentos",
        height=460, **_LAYOUT,
    )
    return fig


def eda_pii_density(balance: dict, total_documents: int) -> go.Figure:
    pii = float(balance.get("pii_characters") or 0.0)
    total = float(balance.get("total_characters") or 0.0)
    no_pii = max(total - pii, 0.0)
    without = float(balance.get("documents_without_pii") or 0.0)
    docs = float(total_documents) or 1.0
    with_pii = max(docs - without, 0.0)

    fig = make_subplots(rows=1, cols=2,
                        subplot_titles=("Densidad de caracteres PII", "Documentos con/sin PII"))
    fig.add_trace(go.Bar(
        x=["PII", "no-PII"], y=[pii, no_pii],
        marker_color=[PALETTE[0], "#C9D6EA"], showlegend=False,
        text=[f"{pii:,.0f}", f"{no_pii:,.0f}"], textposition="outside",
        customdata=[[_pct(pii, total)], [_pct(no_pii, total)]],
        hovertemplate=("<b>%{x}</b><br>Caracteres: %{y:,.0f}"
                       "<br>% del total: %{customdata[0]:.2f}%<extra></extra>"),
    ), row=1, col=1)
    fig.add_trace(go.Bar(
        x=["con PII", "sin PII"], y=[with_pii, without],
        marker_color=[PALETTE[1], "#EAD9C9"], showlegend=False,
        text=[f"{with_pii:,.0f}", f"{without:,.0f}"], textposition="outside",
        customdata=[[_pct(with_pii, docs)], [_pct(without, docs)]],
        hovertemplate=("<b>%{x}</b><br>Documentos: %{y:,.0f}"
                       "<br>% del corpus: %{customdata[0]:.2f}%<extra></extra>"),
    ), row=1, col=2)
    fig.update_layout(title="Densidad de información personal · ai4privacy es",
                      height=440, **_LAYOUT)
    return fig


# ------------------------------------------------------------------ entrenamiento
def training_duration(status: dict, cv: dict) -> go.Figure | None:
    models = status.get("models") or {}
    names = [n for n in MODEL_ORDER if models.get(n)]
    if not names:
        return None
    minutes, seconds_list, n_folds = [], [], []
    for name in names:
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        seconds = sum(float(f.get("seconds") or 0.0) for f in folds)
        seconds_list.append(seconds)
        minutes.append(seconds / 60.0)
        n_folds.append(len(folds))
    total = sum(minutes) or 1.0
    fig = go.Figure(go.Bar(
        x=names, y=minutes, marker_color=PALETTE[0],
        text=[f"{m:.1f} min" for m in minutes], textposition="outside",
        customdata=[[s, n, _pct(m, total)] for s, n, m in zip(seconds_list, n_folds, minutes)],
        hovertemplate=("<b>%{x}</b><br>Duración: %{y:.1f} min (%{customdata[0]:,.0f} s)"
                       "<br>Folds externos: %{customdata[1]}"
                       "<br>% del tiempo total: %{customdata[2]:.2f}%<extra></extra>"),
    ))
    fig.update_layout(title="Tiempo de entrenamiento por modelo · CV anidada",
                      xaxis_title="modelo", yaxis_title="Minutos (suma de folds)",
                      height=460, **_LAYOUT)
    return fig


def training_timeline(status: dict) -> go.Figure | None:
    from datetime import datetime

    models = status.get("models") or {}
    rows = []
    for name, block in models.items():
        start, end = (block or {}).get("started_at"), (block or {}).get("finished_at")
        if not start or not end:
            continue
        try:
            rows.append((name, datetime.fromisoformat(start), datetime.fromisoformat(end)))
        except (TypeError, ValueError):
            continue
    if not rows:
        return None
    rows.sort(key=lambda r: r[1])
    base = rows[0][1]
    starts = [(t0 - base).total_seconds() / 3600.0 for _, t0, _ in rows]
    durations = [(t1 - t0).total_seconds() / 3600.0 for _, t0, t1 in rows]
    names = [r[0] for r in rows]
    fig = go.Figure(go.Bar(
        x=durations, y=names, base=starts, orientation="h",
        marker_color=[PALETTE[i % len(PALETTE)] for i in range(len(names))],
        text=[f"{d * 60:.0f} min" for d in durations], textposition="outside",
        customdata=[[r[1].strftime("%Y-%m-%d %H:%M"), r[2].strftime("%Y-%m-%d %H:%M")]
                    for r in rows],
        hovertemplate=("<b>%{y}</b><br>Inicio: %{customdata[0]}<br>Fin: %{customdata[1]}"
                       "<br>Duración: %{x:.2f} h<extra></extra>"),
    ))
    fig.update_layout(title="Cronología real de los entrenamientos",
                      xaxis_title="Horas desde el primer entrenamiento",
                      height=max(340, 60 * len(names) + 140), **_LAYOUT)
    return fig


# --------------------------------------------------------------- hiperparámetros
_HP_KEYS = (
    ("learning_rate", "Learning rate", ".2e"),
    ("batch_size", "Batch size", ".0f"),
    ("epochs", "Épocas", ".0f"),
    ("warmup_ratio", "Warmup ratio", ".3f"),
    ("weight_decay", "Weight decay", ".3f"),
)


def _hp_models(hp_by_model: dict[str, dict]) -> list[str]:
    return [m for m in MODEL_ORDER if hp_by_model.get(m)]


def hyperparameter_panels(hp_by_model: dict[str, dict]) -> go.Figure | None:
    models = _hp_models(hp_by_model)
    if not models:
        return None
    fig = make_subplots(rows=1, cols=len(_HP_KEYS),
                        subplot_titles=[title for _, title, _ in _HP_KEYS])
    for col, (key, _title, fmt) in enumerate(_HP_KEYS, start=1):
        values = [float((hp_by_model.get(m) or {}).get(key) or 0.0) for m in models]
        fig.add_trace(go.Bar(
            x=models, y=values, marker_color=PALETTE[0], showlegend=False,
            text=[format(v, fmt) for v in values], textposition="outside",
            customdata=[[m] for m in models],
            hovertemplate="<b>%{customdata[0]}</b><br>" + key +
                          ": %{y:" + fmt + "}<extra></extra>",
        ), row=1, col=col)
    fig.update_layout(title="Mejores hiperparámetros (Optuna) por modelo",
                      height=440, showlegend=False,
                      **{k: v for k, v in _LAYOUT.items() if k != "legend"})
    for col in range(1, len(_HP_KEYS) + 1):
        fig.update_xaxes(tickangle=-60, tickfont=dict(size=9), row=1, col=col)
    return fig


def hyperparameter_heatmap(hp_by_model: dict[str, dict]) -> go.Figure | None:
    models = _hp_models(hp_by_model)
    if not models:
        return None
    keys = [k for k, _, _ in _HP_KEYS]
    raw = [[float((hp_by_model.get(m) or {}).get(k) or 0.0) for k in keys] for m in models]
    norm = [[0.0] * len(keys) for _ in models]
    for j in range(len(keys)):
        col = [row[j] for row in raw]
        span = max(col) - min(col)
        for i in range(len(models)):
            norm[i][j] = (col[i] - min(col)) / span if span > 0 else 0.5
    text = [[f"{raw[i][j]:.3g}" for j in range(len(keys))] for i in range(len(models))]
    fig = go.Figure(go.Heatmap(
        z=norm, x=keys, y=models, zmin=0, zmax=1, colorscale="YlGnBu",
        text=text, texttemplate="%{text}", textfont=dict(size=11),
        customdata=[[[raw[i][j]] for j in range(len(keys))] for i in range(len(models))],
        hovertemplate=("<b>%{y}</b> · %{x}<br>Valor real: %{customdata[0]:.4g}"
                       "<br>Normalizado (0-1): %{z:.3f}<extra></extra>"),
        colorbar=dict(title="norm."),
    ))
    fig.update_layout(title="Hiperparámetros normalizados por modelo (0 = mínimo, 1 = máximo)",
                      height=max(320, 60 * len(models) + 170), **_LAYOUT)
    fig.update_xaxes(tickangle=-20)
    return fig


# ---------------------------------------------------------- validación cruzada
def cv_boxplot(folds_by_model: dict[str, list[float]]) -> go.Figure | None:
    names = [n for n in MODEL_ORDER if folds_by_model.get(n)]
    if not names:
        return None
    fig = go.Figure()
    for i, name in enumerate(names):
        values = [float(v) for v in folds_by_model[name]]
        mean = sum(values) / len(values) if values else 0.0
        fig.add_trace(go.Box(
            y=values, name=name, boxmean=True,
            marker_color=PALETTE[i % len(PALETTE)],
            customdata=[[mean] for _ in values],
            hovertemplate=("<b>" + name + "</b><br>F1-macro del fold: %{y:.6f}"
                           "<br>Media del modelo: %{customdata[0]:.6f}<extra></extra>"),
        ))
    fig.update_layout(title="Dispersión del F1-macro entre folds (se muestra la varianza real)",
                      yaxis_title="F1-macro por fold externo", height=460, **_LAYOUT)
    return fig


def cv_metric_grouped(summary_by_model: dict[str, dict]) -> go.Figure | None:
    def _mean(value) -> float:
        if isinstance(value, dict):
            return float(value.get("mean") or 0.0)
        return float(value or 0.0)

    names = [n for n in MODEL_ORDER if summary_by_model.get(n)]
    if not names:
        return None
    f1 = [_mean((summary_by_model.get(n) or {}).get("f1_macro")) for n in names]
    crit = [_mean((summary_by_model.get(n) or {}).get("critical_f1")) for n in names]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="F1-macro (CV)", x=names, y=f1, marker_color=PALETTE[0],
        text=[f"{v:.5f}" for v in f1], textposition="outside",
        customdata=[[v] for v in f1],
        hovertemplate="<b>%{x}</b><br>F1-macro (CV): %{y:.6f}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="F1 crítico (desempate)", x=names, y=crit, marker_color=PALETTE[4],
        text=[f"{v:.5f}" for v in crit], textposition="outside",
        customdata=[[v] for v in crit],
        hovertemplate="<b>%{x}</b><br>F1 en entidades críticas: %{y:.6f}<extra></extra>",
    ))
    fig.update_layout(barmode="group", title="Métrica primaria vs desempate por modelo",
                      xaxis_title="modelo", yaxis_title="F1", height=480, **_LAYOUT)
    return fig


def cv_folds_bar(cv_by_model: dict[str, list[dict]]) -> go.Figure | None:
    names = [n for n in MODEL_ORDER if cv_by_model.get(n)]
    if not names:
        return None
    means, stds, counts = [], [], []
    for name in names:
        values = [float(f["f1_macro"]) for f in cv_by_model[name] if f.get("f1_macro") is not None]
        counts.append(len(values))
        means.append(sum(values) / len(values) if values else 0.0)
        if len(values) > 1:
            mean = means[-1]
            stds.append((sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** 0.5)
        else:
            stds.append(0.0)
    total = sum(means) or 1.0
    fig = go.Figure(go.Bar(
        x=names, y=means, marker_color=PALETTE[0],
        error_y=dict(type="data", array=stds, visible=True, color="#475467"),
        text=[f"{m:.5f}" for m in means], textposition="outside",
        customdata=[[s, n, _pct(m, total)] for s, n, m in zip(stds, counts, means)],
        hovertemplate=("<b>%{x}</b><br>F1-macro medio: %{y:.6f} ± %{customdata[0]:.6f}"
                       "<br>Folds externos: %{customdata[1]}"
                       "<br>% de la suma de medias: %{customdata[2]:.2f}%<extra></extra>"),
    ))
    fig.update_layout(title="F1-macro por modelo · media ± desviación entre folds externos",
                      xaxis_title="modelo", yaxis_title="F1-macro (CV anidada)",
                      yaxis=dict(range=[0, 1]), height=480, **_LAYOUT)
    return fig


# --------------------------------------------------------------- estadística
def mcnemar_heatmap(rows: list[dict], model_order: list[str] | None = None) -> go.Figure | None:
    models = model_order or sorted({r.get("model_a") for r in rows} | {r.get("model_b") for r in rows})
    if not rows or not models:
        return None
    index = {m: i for i, m in enumerate(models)}
    pvals: dict[tuple[int, int], float] = {}
    for row in rows:
        a, b, p = row.get("model_a"), row.get("model_b"), row.get("p_value")
        if a in index and b in index and p is not None:
            pvals[(index[b], index[a])] = float(p)
    z = [[pvals.get((i, j)) for j in range(len(models))] for i in range(len(models))]
    text = [["—" if z[i][j] is None else f"{z[i][j]:.3f}" for j in range(len(models))]
            for i in range(len(models))]
    fig = go.Figure(go.Heatmap(
        z=z, x=models, y=models, zmin=0, zmax=0.25, colorscale="RdYlGn",
        text=text, texttemplate="%{text}", textfont=dict(size=11),
        hovertemplate=("<b>%{y}</b> vs <b>%{x}</b><br>p-valor: %{z:.4f}"
                       "<br>α = 0.05 → %{z}<extra></extra>"),
        colorbar=dict(title="p-valor"),
    ))
    fig.update_layout(title="p-valor de McNemar entre pares de modelos",
                      height=max(400, 56 * len(models) + 180), **_LAYOUT)
    fig.update_xaxes(tickangle=-30)
    return fig


def ci_forest(summary_by_model: dict[str, dict]) -> go.Figure | None:
    names = [n for n in MODEL_ORDER if summary_by_model.get(n)]
    if not names:
        return None
    means, plus, minus, lows, highs = [], [], [], [], []
    for name in names:
        block = summary_by_model.get(name) or {}
        mean = float(block.get("mean") or 0.0)
        lo = float(block.get("ci_lower") if block.get("ci_lower") is not None else mean)
        hi = float(block.get("ci_upper") if block.get("ci_upper") is not None else mean)
        means.append(mean)
        lows.append(lo)
        highs.append(hi)
        plus.append(max(hi - mean, 0.0))
        minus.append(max(mean - lo, 0.0))
    fig = go.Figure(go.Scatter(
        x=means, y=names, mode="markers",
        marker=dict(size=11, color=[PALETTE[i % len(PALETTE)] for i in range(len(names))]),
        error_x=dict(type="data", symmetric=False, array=plus, arrayminus=minus,
                     color="#475467", thickness=1.6),
        customdata=[[lo, hi] for lo, hi in zip(lows, highs)],
        hovertemplate=("<b>%{y}</b><br>F1-macro medio: %{x:.6f}"
                       "<br>IC95 %: [%{customdata[0]:.6f}, %{customdata[1]:.6f}]<extra></extra>"),
    ))
    fig.update_layout(title="Intervalos de confianza del F1-macro por modelo",
                      xaxis_title="F1-macro (media e IC95 %)", height=440, **_LAYOUT)
    return fig


def bootstrap_distribution(dists: dict[str, list[float]]) -> go.Figure | None:
    plotted = [(name, values) for name, values in dists.items() if values]
    if not plotted:
        return None
    fig = go.Figure()
    for i, (name, values) in enumerate(plotted):
        values = [float(v) for v in values]
        mean = sum(values) / len(values)
        fig.add_trace(go.Histogram(
            x=values, name=name, nbinsx=40, opacity=0.5, histnorm="probability density",
            marker_color=PALETTE[i % len(PALETTE)],
            hovertemplate=("<b>" + name + "</b><br>F1-micro ≈ %{x:.6f}"
                           "<br>Densidad: %{y:.2f}<extra></extra>"),
        ))
        fig.add_vline(x=mean, line=dict(color=PALETTE[i % len(PALETTE)], width=1.4, dash="dash"))
    fig.update_layout(barmode="overlay", title="Distribución bootstrap del F1 (1000 remuestreos, semilla 42)",
                      xaxis_title="F1-micro (remuestreo bootstrap)", yaxis_title="Densidad",
                      height=460, **_LAYOUT)
    if plotted:
        fig.add_annotation(xref="paper", yref="paper", x=0.99, y=0.02, showarrow=False,
                           text="líneas discontinuas = media", font=dict(size=11, color="#475467"),
                           xanchor="right")
    return fig


# ----------------------------------------------------------------- selección
def selection_ranking(rows: list[dict]) -> go.Figure | None:
    if not rows:
        return None
    names = [r.get("model") for r in rows]
    metrics = [
        ("F1-macro CV", [float(r.get("f1_macro") or 0.0) for r in rows]),
        ("F1 crítico", [float(r.get("critical_f1") or 0.0) for r in rows]),
        ("F1 test reservado", [float(r.get("test_f1_macro") or 0.0) for r in rows]),
        ("F1 externo (mapa)", [float(r.get("external_f1_macro") or 0.0) for r in rows]),
    ]
    fig = go.Figure()
    for k, (label, values) in enumerate(metrics):
        fig.add_trace(go.Bar(
            name=label, x=names, y=values, marker_color=PALETTE[k % len(PALETTE)],
            customdata=[[v] for v in values],
            hovertemplate="<b>%{x}</b><br>" + label + ": %{y:.6f}<extra></extra>",
        ))
    fig.update_layout(barmode="group", title="Comparativa de métricas por modelo · ranking de selección",
                      xaxis_title="modelo", yaxis_title="F1", height=500, **_LAYOUT)
    return fig


def external_vs_cv(rows: list[dict]) -> go.Figure | None:
    if not rows:
        return None
    xs = [float(r.get("f1_macro") or 0.0) for r in rows]
    ys = [float(r.get("external_f1_macro") or 0.0) for r in rows]
    names = [str(r.get("model")) for r in rows]
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers+text", text=names, textposition="top center",
        marker=dict(size=13, color=[PALETTE[i % len(PALETTE)] for i in range(len(names))]),
        customdata=[[r.get("rank")] for r in rows],
        hovertemplate=("<b>%{text}</b><br>F1-macro CV: %{x:.6f}"
                       "<br>F1 test externo: %{y:.6f}<br>ranking: %{customdata[0]}<extra></extra>"),
    ))
    fig.update_layout(title="Generalización: CV vs test externo (no comparables en escala)",
                      xaxis_title="F1-macro en CV (ai4privacy es)",
                      yaxis_title="F1-macro en test externo (mapa es)",
                      height=500, **_LAYOUT)
    return fig


# ------------------------------------------------------------------ registro
def _fig_eda_entity_distribution() -> go.Figure | None:
    data = _load(results_io.EDA_SUMMARY) or {}
    counts = (data.get("entities") or {}).get("normalized_type_counts") or {}
    return eda_entity_distribution(counts) if counts else None


def _fig_eda_label_counts_by_split() -> go.Figure | None:
    data = _load(results_io.EDA_SUMMARY) or {}
    by_split = (data.get("entities") or {}).get("label_counts_by_split") or {}
    return eda_label_counts_by_split(by_split) if by_split else None


def _fig_eda_text_lengths() -> go.Figure | None:
    data = _load(results_io.EDA_SUMMARY) or {}
    hist = (data.get("text_length") or {}).get("histogram") or {}
    return eda_text_lengths(hist) if hist.get("counts") else None


def _fig_eda_entities_per_doc() -> go.Figure | None:
    data = _load(results_io.EDA_SUMMARY) or {}
    hist = (data.get("entities") or {}).get("entities_per_doc_histogram") or {}
    return eda_entities_per_doc(hist) if hist.get("counts") else None


def _fig_eda_pii_density() -> go.Figure | None:
    data = _load(results_io.EDA_SUMMARY) or {}
    balance = data.get("class_balance") or {}
    if not balance:
        return None
    return eda_pii_density(balance, (data.get("dataset") or {}).get("total_documents", 0))


def _fig_training_duration() -> go.Figure | None:
    return training_duration(_load(results_io.TRAINING_STATUS) or {}, _load(results_io.CV_RESULTS) or {})


def _fig_training_timeline() -> go.Figure | None:
    return training_timeline(_load(results_io.TRAINING_STATUS) or {})


def _hp_by_model() -> dict[str, dict]:
    metrics = _load(results_io.MODEL_METRICS) or {}
    return {
        name: (entry or {}).get("best_hyperparameters") or {}
        for name, entry in (metrics.get("models") or {}).items()
    }


def _fig_hyperparameter_panels() -> go.Figure | None:
    return hyperparameter_panels(_hp_by_model())


def _fig_hyperparameter_heatmap() -> go.Figure | None:
    return hyperparameter_heatmap(_hp_by_model())


def _fig_cv_boxplot() -> go.Figure | None:
    cv = _load(results_io.CV_RESULTS) or {}
    folds_by_model = {}
    for name in MODEL_ORDER:
        folds = ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        values = [float(f["f1_macro"]) for f in folds if f.get("f1_macro") is not None]
        if values:
            folds_by_model[name] = values
    return cv_boxplot(folds_by_model)


def _fig_cv_metric_grouped() -> go.Figure | None:
    metrics = _load(results_io.MODEL_METRICS) or {}
    return cv_metric_grouped({
        name: ((entry or {}).get("cv") or {})
        for name, entry in (metrics.get("models") or {}).items()
    })


def _fig_cv_folds_bar() -> go.Figure | None:
    cv = _load(results_io.CV_RESULTS) or {}
    return cv_folds_bar({
        name: ((cv.get("models") or {}).get(name) or {}).get("folds") or []
        for name in MODEL_ORDER
    })


def _fig_mcnemar_heatmap() -> go.Figure | None:
    tests = _load(results_io.STATISTICAL_TESTS) or {}
    return mcnemar_heatmap(tests.get("mcnemar") or [], model_order=list(MODEL_ORDER))


def _fig_ci_forest() -> go.Figure | None:
    metrics = _load(results_io.MODEL_METRICS) or {}
    return ci_forest({
        name: (((entry or {}).get("cv") or {}).get("f1_macro")) or {}
        for name, entry in (metrics.get("models") or {}).items()
    })


def _fig_bootstrap_distribution() -> go.Figure | None:
    tests = _load(results_io.STATISTICAL_TESTS) or {}
    return bootstrap_distribution({
        name: (block or {}).get("distribution") or []
        for name, block in (tests.get("bootstrap") or {}).items()
    })


def _fig_selection_ranking() -> go.Figure | None:
    comparison = _load(results_io.MODEL_COMPARISON) or {}
    return selection_ranking(comparison.get("rows") or [])


def _fig_external_vs_cv() -> go.Figure | None:
    comparison = _load(results_io.MODEL_COMPARISON) or {}
    return external_vs_cv(comparison.get("rows") or [])


BUILDERS: dict[str, Callable[[], go.Figure | None]] = {
    "eda_entity_distribution.png": _fig_eda_entity_distribution,
    "eda_label_counts_by_split.png": _fig_eda_label_counts_by_split,
    "eda_text_lengths.png": _fig_eda_text_lengths,
    "eda_entities_per_doc.png": _fig_eda_entities_per_doc,
    "eda_pii_density.png": _fig_eda_pii_density,
    "training_duration.png": _fig_training_duration,
    "training_timeline.png": _fig_training_timeline,
    "hyperparameter_panels.png": _fig_hyperparameter_panels,
    "hyperparameter_heatmap.png": _fig_hyperparameter_heatmap,
    "cv_boxplot.png": _fig_cv_boxplot,
    "cv_metric_grouped.png": _fig_cv_metric_grouped,
    "cv_folds_bar.png": _fig_cv_folds_bar,
    "mcnemar_heatmap.png": _fig_mcnemar_heatmap,
    "ci_forest.png": _fig_ci_forest,
    "bootstrap_dist.png": _fig_bootstrap_distribution,
    "selection_ranking.png": _fig_selection_ranking,
    "external_vs_cv.png": _fig_external_vs_cv,
}


def build(filename: str) -> go.Figure | None:
    """Devuelve la figura interactiva equivalente al PNG ``filename`` (o ``None`` si no existe).

    Solo se registran las figuras con datos crudos disponibles en ``results/``; el resto se sigue
    mostrando como imagen 600 ppp.
    """
    builder = BUILDERS.get(filename)
    return builder() if builder else None
