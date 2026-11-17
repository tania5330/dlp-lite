"""Gráficos del motor de IA. Todas las figuras se guardan a 600 DPI."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # backend sin display (consistente en servidor y en Streamlit)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from pipeline import paths  # noqa: E402

DPI = 600

# Paleta institucional coherente con el frontend de DLP-lite.
PALETTE = ("#2E5AAC", "#3E8E7E", "#B5651D", "#8E44AD", "#C0392B", "#D4A017")

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#CCCCCC",
    "axes.grid": True,
    "grid.color": "#E8E8E8",
    "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "font.size": 9,
})


def _fig(w: float = 8.0, h: float = 5.0):
    fig, ax = plt.subplots(figsize=(w, h), dpi=DPI)
    return fig, ax


def _annotate(ax, positions, values, fmt="{:.4f}", dy_frac: float = 0.01) -> None:
    """Escribe el valor sobre cada barra (etiqueta legible a 600 DPI)."""
    span = (max(values) if values else 1.0) - (min(values) if values else 0.0)
    offset = (span or 1.0) * dy_frac
    for pos, value in zip(positions, values):
        ax.text(pos, value + offset, fmt.format(value), ha="center", va="bottom", fontsize=7)


def _save(fig, path: Path | str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(p, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    return str(p)


# --------------------------------------------------------------------------- EDA
def eda_entity_distribution(counts: dict[str, int], path: Path | str | None = None) -> str:
    path = path or (paths.PLOTS_DIR / "eda_entity_distribution.png")
    labels = list(counts.keys())
    values = [counts[k] for k in labels]
    fig, ax = _fig(10.0, max(4.0, 0.35 * len(labels)))
    ax.barh(labels[::-1], values[::-1], color="#2E5AAC")
    ax.set_xlabel("Ocurrencias en el subconjunto español (ai4privacy)")
    ax.set_title("Distribución de entidades PII · ai4privacy es")
    for i, v in enumerate(values[::-1]):
        ax.text(v, i, f" {v:,}", va="center", fontsize=8)
    return _save(fig, path)


def eda_text_lengths(lengths: list[int], path: Path | str | None = None) -> str:
    path = path or (paths.PLOTS_DIR / "eda_text_lengths.png")
    fig, ax = _fig(8.0, 4.5)
    ax.hist(lengths, bins=50, color="#3E8E7E", edgecolor="white")
    ax.set_xlabel("Longitud del texto (caracteres)")
    ax.set_ylabel("Frecuencia")
    ax.set_title("Distribución de longitud de textos · ai4privacy es")
    return _save(fig, path)


def eda_entities_per_doc(values: list[int], path: Path | str | None = None) -> str:
    path = path or (paths.PLOTS_DIR / "eda_entities_per_doc.png")
    fig, ax = _fig(8.0, 4.5)
    ax.hist(values, bins=range(0, max(values or [0]) + 2), color="#B5651D", edgecolor="white", align="left")
    ax.set_xlabel("Entidades PII por documento")
    ax.set_ylabel("Nº de documentos")
    ax.set_title("Densidad de entidades por documento · ai4privacy es")
    return _save(fig, path)


def eda_split_balance(sizes: dict[str, int], path: Path | str | None = None) -> str:
    path = path or (paths.PLOTS_DIR / "eda_split_balance.png")
    fig, ax = _fig(7.0, 4.0)
    names = list(sizes.keys())
    values = [sizes[k] for k in names]
    bars = ax.bar(names, values, color=["#2E5AAC", "#8AA9D6", "#C9D6EA"])
    ax.set_ylabel("Documentos")
    ax.set_title("Partición estratificada 70 / 15 / 15 · ai4privacy es")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value, f"{value:,}", ha="center", va="bottom", fontsize=9)
    return _save(fig, path)


# --------------------------------------------------------------- evaluación
def confusion_matrix_heatmap(matrix: np.ndarray, labels: list[str], path: Path | str | None = None,
                             title: str = "Matriz de confusión (token-level)") -> str:
    path = path or (paths.PLOTS_DIR / "confusion_matrix.png")
    fig, ax = _fig(max(6.0, 0.4 * len(labels)), max(5.0, 0.4 * len(labels)))
    im = ax.imshow(matrix, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(labels)), labels, rotation=90, fontsize=6)
    ax.set_yticks(range(len(labels)), labels, fontsize=6)
    ax.set_xlabel("Predicho")
    ax.set_ylabel("Real")
    ax.set_title(title)
    fig.colorbar(im, ax=ax, fraction=0.046)
    return _save(fig, path)


def pr_roc_curves(roc: dict, pr: dict, path: Path | str | None = None, title: str = "ROC / PR · PII vs no-PII") -> str:
    path = path or (paths.PLOTS_DIR / "roc_pr.png")
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.5), dpi=DPI)
    if roc.get("available"):
        axes[0].plot(roc["roc"]["fpr"], roc["roc"]["tpr"], color="#2E5AAC",
                     label=f"AUC = {roc['roc']['auc']:.4f}")
        axes[0].plot([0, 1], [0, 1], "--", color="gray", linewidth=0.8)
        axes[0].set_xlabel("Falsos positivos")
        axes[0].set_ylabel("Verdaderos positivos")
        axes[0].set_title("Curva ROC")
        axes[0].legend()
    else:
        axes[0].text(0.5, 0.5, "ROC no disponible", ha="center", va="center")
        axes[0].set_axis_off()
    if pr.get("available"):
        axes[1].plot(pr["pr"]["recall"], pr["pr"]["precision"], color="#3E8E7E",
                     label=f"AP = {pr['pr']['average_precision']:.4f}")
        axes[1].set_xlabel("Recall")
        axes[1].set_ylabel("Precision")
        axes[1].set_title("Curva Precision-Recall")
        axes[1].legend()
    else:
        axes[1].text(0.5, 0.5, "PR no disponible", ha="center", va="center")
        axes[1].set_axis_off()
    fig.suptitle(title)
    return _save(fig, path)


def cv_folds_bar(cv_by_model: dict[str, list[dict]], path: Path | str | None = None) -> str:
    """Barras con barras de error: media ± desviación del F1-macro por fold y modelo."""
    path = path or (paths.PLOTS_DIR / "cv_folds_bar.png")
    names = [n for n in cv_by_model if cv_by_model[n]]
    fig, ax = _fig(max(7.0, 1.4 * max(1, len(names))), 5.0)
    if not names:
        ax.text(0.5, 0.5, "Sin resultados de validación cruzada", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)

    means, stds = [], []
    for name in names:
        values = [f["f1_macro"] for f in cv_by_model[name] if f.get("f1_macro") is not None]
        means.append(float(np.mean(values)) if values else 0.0)
        stds.append(float(np.std(values, ddof=1)) if len(values) > 1 else 0.0)
    positions = np.arange(len(names))
    ax.bar(positions, means, yerr=stds, capsize=2, color="#2E5AAC", alpha=0.85)
    ax.set_xticks(positions, names, rotation=20, ha="right")
    ax.set_ylabel("F1-macro (CV anidada 5×3)")
    ax.set_ylim(0, 1)
    ax.set_title("F1-macro por modelo · media ± desviación entre folds externos")
    return _save(fig, path)


def bootstrap_distribution(dists: dict[str, list[float]], path: Path | str | None = None) -> str:
    path = path or (paths.PLOTS_DIR / "bootstrap_dist.png")
    fig, ax = _fig(9.0, 4.5)
    plotted = False
    for name, values in dists.items():
        if values:
            ax.hist(values, bins=40, alpha=0.5, label=name, density=True)
            plotted = True
    if not plotted:
        ax.text(0.5, 0.5, "Sin remuestreos bootstrap", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    ax.set_xlabel("F1-micro (remuestreo bootstrap)")
    ax.set_ylabel("Densidad")
    ax.set_title("Distribución bootstrap del F1 (1000 remuestreos, semilla 42)")
    ax.legend()
    return _save(fig, path)


# ------------------------------------------------------------- EDA adicional
def eda_label_counts_by_split(counts_by_split: dict[str, dict[str, int]],
                              path: Path | str | None = None) -> str:
    """Barras agrupadas: ocurrencias de cada etiqueta cruda por partición."""
    path = path or (paths.PLOTS_DIR / "eda_label_counts_by_split.png")
    labels = sorted({lab for counts in counts_by_split.values() for lab in (counts or {})})
    splits = [s for s in ("train", "validation", "test") if s in counts_by_split]
    fig, ax = _fig(max(9.0, 0.55 * len(labels)), 5.0)
    positions = np.arange(len(labels))
    width = 0.8 / max(1, len(splits))
    for i, split in enumerate(splits):
        counts = counts_by_split.get(split) or {}
        values = [counts.get(lab, 0) for lab in labels]
        ax.bar(positions + i * width, values, width, label=split, color=PALETTE[i % len(PALETTE)])
    ax.set_xticks(positions + width * (len(splits) - 1) / 2, labels, rotation=45, ha="right")
    ax.set_ylabel("Ocurrencias")
    ax.set_title("Etiquetas PII por partición · ai4privacy es")
    ax.legend(title="partición")
    return _save(fig, path)


def eda_pii_density(balance: dict, path: Path | str | None = None) -> str:
    """Dos paneles: proporción de caracteres PII y documentos sin PII."""
    path = path or (paths.PLOTS_DIR / "eda_pii_density.png")
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.2), dpi=DPI)
    pii = float(balance.get("pii_characters", 0.0))
    total = float(balance.get("total_characters", 0.0))
    axes[0].bar(["PII", "no-PII"], [pii, max(total - pii, 0.0)],
                color=[PALETTE[0], "#C9D6EA"])
    axes[0].set_ylabel("Caracteres")
    axes[0].set_title("Densidad de caracteres PII")
    for i, value in enumerate([pii, max(total - pii, 0.0)]):
        axes[0].text(i, value, f"{value:,.0f}", ha="center", va="bottom", fontsize=7)
    without = float(balance.get("documents_without_pii", 0.0))
    docs = float(balance.get("total_documents", 0.0)) or 1.0
    axes[1].bar(["con PII", "sin PII"], [max(docs - without, 0.0), without],
                color=[PALETTE[1], "#EAD9C9"])
    axes[1].set_ylabel("Documentos")
    axes[1].set_title("Documentos con/sin PII")
    for i, value in enumerate([max(docs - without, 0.0), without]):
        axes[1].text(i, value, f"{value:,.0f}", ha="center", va="bottom", fontsize=7)
    fig.suptitle("Densidad de información personal · ai4privacy es")
    return _save(fig, path)


# --------------------------------------------------------- entrenamiento
def training_duration(status: dict, path: Path | str | None = None) -> str:
    """Duración total (suma de folds) por modelo, en minutos."""
    path = path or (paths.PLOTS_DIR / "training_duration.png")
    cv = paths.result_path("cv_results.json")
    from pipeline import results_io  # import local para evitar ciclos

    cv_data = results_io.read_json(cv, {}) or {}
    models = (status.get("models") or {})
    names = [n for n in models if models[n]]
    seconds = []
    for name in names:
        folds = ((cv_data.get("models") or {}).get(name) or {}).get("folds") or []
        seconds.append(sum(float(f.get("seconds") or 0.0) for f in folds))
    minutes = [s / 60.0 for s in seconds]
    fig, ax = _fig(max(7.0, 1.3 * len(names)), 4.6)
    positions = np.arange(len(names))
    bars = ax.bar(positions, minutes, color=PALETTE[0])
    ax.set_xticks(positions, names, rotation=20, ha="right")
    ax.set_ylabel("Minutos (suma de folds)")
    ax.set_title("Tiempo de entrenamiento por modelo · CV anidada")
    for bar, value in zip(bars, minutes):
        ax.text(bar.get_x() + bar.get_width() / 2, value, f"{value:.1f} min",
                ha="center", va="bottom", fontsize=7)
    return _save(fig, path)


def training_timeline(status: dict, path: Path | str | None = None) -> str:
    """Línea temporal: inicio y fin reales de cada entrenamiento."""
    from datetime import datetime

    path = path or (paths.PLOTS_DIR / "training_timeline.png")
    models = status.get("models") or {}
    rows = []
    for name, block in models.items():
        start = block.get("started_at")
        end = block.get("finished_at")
        if not start or not end:
            continue
        try:
            t0 = datetime.fromisoformat(start)
            t1 = datetime.fromisoformat(end)
        except ValueError:
            continue
        rows.append((name, t0, t1))
    fig, ax = _fig(9.0, max(3.2, 0.7 * max(1, len(rows))))
    if not rows:
        ax.text(0.5, 0.5, "Sin marcas temporales de entrenamiento", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    base = min(r[1] for r in rows)
    for i, (name, t0, t1) in enumerate(sorted(rows, key=lambda r: r[1])):
        start_h = (t0 - base).total_seconds() / 3600.0
        dur_h = (t1 - t0).total_seconds() / 3600.0
        ax.barh(i, dur_h, left=start_h, color=PALETTE[i % len(PALETTE)], alpha=0.9)
        ax.text(start_h + dur_h, i, f" {dur_h * 60:.0f} min", va="center", fontsize=7)
    ax.set_yticks(range(len(rows)), [r[0] for r in sorted(rows, key=lambda r: r[1])])
    ax.set_xlabel("Horas desde el primer entrenamiento")
    ax.set_title("Cronología real de los entrenamientos")
    return _save(fig, path)


# --------------------------------------------------------- hiperparámetros
def hyperparameter_panels(hp_by_model: dict[str, dict], path: Path | str | None = None) -> str:
    """Rejilla de 5 paneles: valor del mejor hiperparámetro por modelo."""
    path = path or (paths.PLOTS_DIR / "hyperparameter_panels.png")
    keys = [
        ("learning_rate", "Learning rate", "{:.2e}"),
        ("batch_size", "Batch size", "{:.0f}"),
        ("epochs", "Épocas", "{:.0f}"),
        ("warmup_ratio", "Warmup ratio", "{:.3f}"),
        ("weight_decay", "Weight decay", "{:.3f}"),
    ]
    models = [m for m in hp_by_model if hp_by_model[m]]
    fig, axes = plt.subplots(1, 5, figsize=(16.0, 4.2), dpi=DPI)
    for ax, (key, title, fmt) in zip(axes, keys):
        values = [float((hp_by_model[m] or {}).get(key) or 0.0) for m in models]
        positions = np.arange(len(models))
        ax.bar(positions, values, color=PALETTE[0])
        ax.set_xticks(positions, models, rotation=60, ha="right", fontsize=6.5)
        ax.set_title(title)
        for pos, value in zip(positions, values):
            ax.text(pos, value, fmt.format(value), ha="center", va="bottom", fontsize=6)
    fig.suptitle("Mejores hiperparámetros (Optuna) por modelo")
    return _save(fig, path)


def hyperparameter_heatmap(hp_by_model: dict[str, dict], path: Path | str | None = None) -> str:
    """Mapa de calor normalizado (0-1) de los hiperparámetros por modelo."""
    path = path or (paths.PLOTS_DIR / "hyperparameter_heatmap.png")
    keys = ["learning_rate", "batch_size", "epochs", "warmup_ratio", "weight_decay"]
    models = [m for m in hp_by_model if hp_by_model[m]]
    matrix = np.array([[float((hp_by_model[m] or {}).get(k) or 0.0) for k in keys] for m in models])
    norm = np.zeros_like(matrix, dtype=float)
    for j in range(matrix.shape[1]):
        col = matrix[:, j]
        span = col.max() - col.min()
        norm[:, j] = (col - col.min()) / span if span > 0 else 0.5
    fig, ax = _fig(max(7.0, 1.3 * len(models)), 4.2)
    im = ax.imshow(norm, cmap="YlGnBu", aspect="auto", vmin=0, vmax=1)
    ax.set_xticks(range(len(keys)), keys, rotation=20, ha="right")
    ax.set_yticks(range(len(models)), models)
    ax.set_title("Hiperparámetros normalizados por modelo (0 = mínimo, 1 = máximo)")
    for i in range(len(models)):
        for j in range(len(keys)):
            ax.text(j, i, f"{matrix[i, j]:.3g}", ha="center", va="center", fontsize=7,
                    color="white" if norm[i, j] > 0.55 else "#222222")
    fig.colorbar(im, ax=ax, fraction=0.046, label="valor normalizado")
    ax.grid(False)
    return _save(fig, path)


# --------------------------------------------------------- validación cruzada
def cv_boxplot(folds_by_model: dict[str, list[float]], path: Path | str | None = None) -> str:
    """Diagrama de caja del F1-macro entre folds externos, por modelo."""
    path = path or (paths.PLOTS_DIR / "cv_boxplot.png")
    names = [n for n in folds_by_model if folds_by_model[n]]
    fig, ax = _fig(max(7.0, 1.3 * max(1, len(names))), 4.6)
    if not names:
        ax.text(0.5, 0.5, "Sin folds de validación cruzada", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    ax.boxplot([folds_by_model[n] for n in names], tick_labels=names, showmeans=True)
    ax.set_ylabel("F1-macro por fold externo")
    ax.set_title("Dispersión del F1-macro entre folds (se muestra la varianza real)")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    return _save(fig, path)


def cv_metric_grouped(summary_by_model: dict[str, dict], path: Path | str | None = None) -> str:
    """Barras agrupadas: F1-macro medio vs F1 en entidades críticas."""
    path = path or (paths.PLOTS_DIR / "cv_metric_grouped.png")

    def _mean(value) -> float:
        if isinstance(value, dict):
            return float(value.get("mean") or 0.0)
        return float(value or 0.0)

    names = list(summary_by_model)
    f1 = [_mean((summary_by_model[n] or {}).get("f1_macro")) for n in names]
    crit = [_mean((summary_by_model[n] or {}).get("critical_f1")) for n in names]
    positions = np.arange(len(names))
    fig, ax = _fig(max(7.5, 1.5 * max(1, len(names))), 4.8)
    ax.bar(positions - 0.2, f1, 0.4, label="F1-macro (CV)", color=PALETTE[0])
    ax.bar(positions + 0.2, crit, 0.4, label="F1 crítico (desempate)", color=PALETTE[4])
    ax.set_xticks(positions, names, rotation=20, ha="right")
    ax.set_ylabel("F1")
    ax.set_title("Métrica primaria vs desempate por modelo")
    ax.legend()
    return _save(fig, path)


# --------------------------------------------------------------- estadística
def mcnemar_heatmap(rows: list[dict], model_order: list[str] | None = None,
                    path: Path | str | None = None) -> str:
    """Mapa de calor de p-valores de McNemar (triangular inferior)."""
    path = path or (paths.PLOTS_DIR / "mcnemar_heatmap.png")
    models = model_order or sorted({r.get("model_a") for r in rows} | {r.get("model_b") for r in rows})
    index = {m: i for i, m in enumerate(models)}
    matrix = np.full((len(models), len(models)), np.nan)
    for row in rows:
        a, b = row.get("model_a"), row.get("model_b")
        p = row.get("p_value")
        if a in index and b in index and p is not None:
            matrix[index[b], index[a]] = float(p)
    fig, ax = _fig(max(6.5, 1.2 * len(models)), max(5.0, 1.2 * len(models)))
    im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=0.25)
    ax.set_xticks(range(len(models)), models, rotation=30, ha="right")
    ax.set_yticks(range(len(models)), models)
    ax.set_title("p-valor de McNemar entre pares de modelos")
    for i in range(len(models)):
        for j in range(len(models)):
            if not np.isnan(matrix[i, j]):
                ax.text(j, i, f"{matrix[i, j]:.3f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, ax=ax, fraction=0.046, label="p-valor (α = 0.05)")
    ax.grid(False)
    return _save(fig, path)


def ci_forest(summary_by_model: dict[str, dict], path: Path | str | None = None) -> str:
    """Forest plot: media e IC95 % del F1-macro por modelo."""
    path = path or (paths.PLOTS_DIR / "ci_forest.png")
    names = [n for n in summary_by_model if summary_by_model[n]]
    fig, ax = _fig(8.5, max(3.5, 0.7 * max(1, len(names))))
    if not names:
        ax.text(0.5, 0.5, "Sin intervalos de confianza", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    for i, name in enumerate(names):
        block = summary_by_model[name] or {}
        mean = float(block.get("mean") or 0.0)
        lo = float(block.get("ci_lower") if block.get("ci_lower") is not None else mean)
        hi = float(block.get("ci_upper") if block.get("ci_upper") is not None else mean)
        ax.errorbar(mean, i, xerr=[[max(mean - lo, 0.0)], [max(hi - mean, 0.0)]],
                    fmt="o", color=PALETTE[i % len(PALETTE)], capsize=4, markersize=6)
    ax.axvline(0.0, color="gray", linestyle="--", linewidth=0.8)
    ax.set_yticks(range(len(names)), names)
    ax.set_xlabel("F1-macro (media e IC95 %)")
    ax.set_title("Intervalos de confianza del F1-macro por modelo")
    return _save(fig, path)


# ----------------------------------------------------------------- selección
def selection_ranking(rows: list[dict], path: Path | str | None = None) -> str:
    """Barras agrupadas con las métricas clave del ranking final."""
    path = path or (paths.PLOTS_DIR / "selection_ranking.png")
    names = [r.get("model") for r in rows]
    metrics = [
        ("F1-macro CV", [float(r.get("f1_macro") or 0.0) for r in rows]),
        ("F1 crítico", [float(r.get("critical_f1") or 0.0) for r in rows]),
        ("F1 test reservado", [float(r.get("test_f1_macro") or 0.0) for r in rows]),
        ("F1 externo (mapa)", [float(r.get("external_f1_macro") or 0.0) for r in rows]),
    ]
    positions = np.arange(len(names))
    width = 0.2
    fig, ax = _fig(max(9.0, 1.6 * max(1, len(names))), 5.0)
    for k, (label, values) in enumerate(metrics):
        ax.bar(positions + (k - 1.5) * width, values, width, label=label, color=PALETTE[k % len(PALETTE)])
    ax.set_xticks(positions, names, rotation=20, ha="right")
    ax.set_ylabel("F1")
    ax.set_title("Comparativa de métricas por modelo · ranking de selección")
    ax.legend(ncol=2, fontsize=7.5)
    return _save(fig, path)


def external_vs_cv(rows: list[dict], path: Path | str | None = None) -> str:
    """Dispersión F1 CV vs F1 en el test externo (mapa) para todos los modelos."""
    path = path or (paths.PLOTS_DIR / "external_vs_cv.png")
    fig, ax = _fig(6.5, 5.0)
    for i, row in enumerate(rows):
        ax.scatter(float(row.get("f1_macro") or 0.0), float(row.get("external_f1_macro") or 0.0),
                   s=60, color=PALETTE[i % len(PALETTE)])
        ax.annotate(str(row.get("model")), (float(row.get("f1_macro") or 0.0),
                    float(row.get("external_f1_macro") or 0.0)), fontsize=7,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("F1-macro en CV (ai4privacy es)")
    ax.set_ylabel("F1-macro en test externo (mapa es)")
    ax.set_title("Generalización: CV vs test externo (no comparables en escala)")
    return _save(fig, path)
