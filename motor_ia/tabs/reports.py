"""Pestaña **Reportes** · previsualización fiel y descarga multi-formato.

Cuatro capacidades, todas **precargadas** desde los JSON reales de ``results/``:

1. **Previsualización fiel** de los tres formatos en una **mini pantalla con scroll** que muestra
   el documento real *tal cual se descarga* (no un volcado de texto plano):

   - **PDF** → se reconstruye el documento como HTML fiel (idéntico contenido que el Word),
     evitando los problemas del visor PDF incrustado.
   - **Word (.docx)** → se reconstruye la página leyendo el propio ``.docx`` (encabezados,
     párrafos, tablas y figuras 600 ppp), respetando las cajas de color.
   - **Excel (.xlsx)** → **una pestaña por sección** (Resumen, EDA, Entrenamiento, Hiperparámetros,
     Selección del modelo, Validación cruzada, Pruebas estadísticas, Limitaciones); cada hoja
     contiene sus tablas y figuras, cada una con su interpretación y su explicabilidad.

2. **Descarga del reporte completo** en **Word (.docx)**, **PDF** y **Excel (.xlsx)**.
3. **Descarga individual** de cada tabla (Excel) y cada figura (PNG · 600 ppp).
4. **Envío por n8n** (opcional).

Nada se recalcula al abrir la pestaña ni al reiniciar la página: los bytes de los reportes se
generan una sola vez y se cachean con la fecha de modificación (``mtime``) de los artefactos.
"""
from __future__ import annotations

import base64
import hashlib
import io
from html import escape as html_escape
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import html as st_html

from config import settings
from integrations.n8n_client import N8NClient
from pipeline import paths, report_builder, results_io
from tabs import _loaders as L

_SOURCE_FILES = (
    results_io.EDA_SUMMARY,
    results_io.TRAINING_STATUS,
    results_io.CV_RESULTS,
    results_io.MODEL_METRICS,
    results_io.MODEL_COMPARISON,
    results_io.STATISTICAL_TESTS,
    results_io.MODEL_REGISTRY,
)

REPORT_TYPES = {
    "Ejecutivo (PDF)": "executive_pdf",
    "Métricas por fold (Excel)": "cv_metrics_xlsx",
    "Informe técnico (Word)": "technical_docx",
}

# Altura (px) de la mini pantalla de cada previsualización.
_PREVIEW_HEIGHT = 720


# --------------------------------------------------------------------------- caché
def _signature() -> str:
    """Firma derivada de los ``mtime`` de los artefactos; invalida la caché al regenerarlos."""
    parts: list[str] = []
    for name in _SOURCE_FILES:
        path = paths.result_path(name)
        parts.append(f"{name}:{path.stat().st_mtime if path.exists() else 0}")
    if paths.PLOTS_DIR.exists():
        pngs = sorted(paths.PLOTS_DIR.glob("*.png"))
        parts.append(f"plots:{len(pngs)}:{sum(p.stat().st_mtime for p in pngs):.3f}")
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


@st.cache_data(show_spinner=False)
def _blocks(signature: str) -> list[dict]:  # noqa: ARG001 - signature invalida la caché
    return report_builder.build_blocks()


@st.cache_data(show_spinner="Generando reportes (Word · PDF · Excel)…")
def _reports(signature: str) -> dict[str, bytes]:  # noqa: ARG001 - signature invalida la caché
    return report_builder.build_all()


@st.cache_data(show_spinner=False)
def _docx_preview_html(docx_bytes: bytes) -> str:
    return _docx_to_html(docx_bytes)


@st.cache_data(show_spinner=False)
def _xlsx_preview(xlsx_bytes: bytes) -> list[dict]:
    return _xlsx_to_sheets(xlsx_bytes)


# ---------------------------------------------------------------------- descargas
def _render_downloads(reports: dict[str, bytes]) -> None:
    st.markdown("#### Descargar el reporte completo")
    st.download_button(
        "⬇️ Word (.docx)", reports["word"], file_name="reporte_motor_ia.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        use_container_width=True, key="rep_docx",
    )
    st.download_button(
        "⬇️ PDF", reports["pdf"], file_name="reporte_motor_ia.pdf",
        mime="application/pdf", use_container_width=True, key="rep_pdf",
    )
    st.download_button(
        "⬇️ Excel (.xlsx)", reports["excel"], file_name="reporte_motor_ia.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True, key="rep_xlsx",
    )


# ------------------------------------------------------------------ previsualización
_PAGE_CSS = """
* { box-sizing: border-box; }
html, body { margin:0; padding:0; }
body { font-family: 'Segoe UI', Arial, sans-serif; color:#1F2937; font-size:13px;
       background:#FFFFFF; }
.doc-page { background:#FFFFFF; max-width:820px; margin:12px auto; padding:28px 34px;
            border:1px solid #C9D2E0; border-radius:6px; box-shadow:0 6px 18px rgba(20,40,80,.12); }
.doc-page h1.doc-title { font-size:20px; color:#1F3A5F; margin:0 0 14px; }
.doc-page h2 { font-size:15px; color:#1F3A5F; margin:18px 0 8px; padding-bottom:3px;
               border-bottom:1px solid #DCE6F5; }
.doc-page h3 { font-size:13px; color:#1F3A5F; margin:14px 0 6px; }
.doc-page p { margin:6px 0; line-height:1.45; }
.doc-page p.doc-bullet { margin:3px 0 3px 10px; }
.tbl-wrap { overflow-x:auto; margin:6px 0 10px; }
table.doc-table { width:100%; border-collapse:collapse; font-size:11px; }
table.doc-table th, table.doc-table td { border:1px solid #B8C4D9; padding:4px 6px;
                                         text-align:left; vertical-align:top; }
table.doc-table th { background:#DCE6F5; }
.doc-fig { text-align:center; margin:8px 0; }
.doc-img { max-width:100%; height:auto; border:1px solid #E3E8F0; border-radius:4px; }
.sheet-title { font-size:13px; color:#1F3A5F; margin:16px 12px 6px; }
.sheet-wrap { overflow:auto; margin:0 12px 18px; border:1px solid #C9D2E0; border-radius:4px;
              background:#fff; }
table.sheet { border-collapse:collapse; font-size:12px; white-space:nowrap; }
table.sheet th, table.sheet td { border:1px solid #D6DEE9; padding:4px 8px; text-align:left;
                                 vertical-align:top; }
table.sheet td.wrap { white-space:normal; max-width:820px; }
table.sheet th { background:#EEF3FA; position:sticky; top:0; }
"""


def _html_viewer(inner_html: str, height: int = _PREVIEW_HEIGHT) -> None:
    """Incrusta un documento HTML en una mini pantalla con scroll (iframe)."""
    document = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<style>{_PAGE_CSS}</style></head><body>{inner_html}</body></html>"
    )
    st_html(document, height=height, scrolling=True)


def _docx_runs_html(paragraph) -> str:
    parts = []
    for run in paragraph.runs:
        text = html_escape(run.text)
        if not text:
            continue
        if run.bold:
            text = f"<strong>{text}</strong>"
        if run.italic:
            text = f"<em>{text}</em>"
        parts.append(text)
    return "".join(parts)


def _docx_cell_fill(cell) -> str | None:
    from docx.oxml.ns import qn

    tc_pr = cell._tc.tcPr
    if tc_pr is None:
        return None
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        return None
    fill = shd.get(qn("w:fill"))
    if not fill or fill.lower() in ("auto", "ffffff"):
        return None
    return fill


def _docx_table_html(table) -> str:
    rows_html = []
    for r_index, row in enumerate(table.rows):
        cells = []
        for cell in row.cells:
            fill = _docx_cell_fill(cell)
            style = f' style="background:#{fill}"' if fill else ""
            tag = "th" if r_index == 0 else "td"
            cells.append(f"<{tag}{style}>{html_escape(cell.text)}</{tag}>")
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return '<div class="tbl-wrap"><table class="doc-table">' + "".join(rows_html) + "</table></div>"


def _docx_paragraph_html(paragraph, document) -> str:
    from docx.oxml.ns import qn

    images = []
    for blip in paragraph._p.findall(".//" + qn("a:blip")):
        rel_id = blip.get(qn("r:embed"))
        if not rel_id:
            continue
        try:
            part = document.part.related_parts[rel_id]
            b64 = base64.b64encode(part.blob).decode("ascii")
            images.append(f'<div class="doc-fig"><img class="doc-img" '
                          f'src="data:image/png;base64,{b64}"/></div>')
        except KeyError:
            continue

    text = _docx_runs_html(paragraph)
    style = (paragraph.style.name or "").lower() if paragraph.style else ""
    if style == "title":
        tag = f'<h1 class="doc-title">{text}</h1>' if text else ""
    elif style.startswith("heading 1"):
        tag = f"<h2>{text}</h2>" if text else ""
    elif style.startswith("heading"):
        tag = f"<h3>{text}</h3>" if text else ""
    elif style.startswith("list bullet"):
        tag = f'<p class="doc-bullet">• {text}</p>' if text else ""
    else:
        tag = f"<p>{text}</p>" if text else ""
    return tag + "".join(images)


def _docx_to_html(docx_bytes: bytes) -> str:
    """Reconstruye el ``.docx`` real como HTML fiel (encabezados, tablas, figuras y cajas)."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(io.BytesIO(docx_bytes))
    parts = []
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            parts.append(_docx_paragraph_html(Paragraph(child, document), document))
        elif child.tag == qn("w:tbl"):
            parts.append(_docx_table_html(Table(child, document)))
    return "".join(parts)


def _cell_fill(cell) -> str | None:
    """Color de fondo real de una celda (``None`` si no tiene relleno propio)."""
    fill = getattr(cell, "fill", None)
    if fill is None or getattr(fill, "patternType", None) is None:
        return None
    rgb = getattr(fill.fgColor, "rgb", None)
    if not isinstance(rgb, str) or len(rgb) < 6:
        return None
    hex_fill = rgb[-6:]
    return None if hex_fill.upper() in ("FFFFFF", "000000") else hex_fill


def _sheet_images(sheet) -> list[tuple[int, str]]:
    """Imágenes embebidas de una hoja como ``(fila_ancla, base64)``."""
    images: list[tuple[int, str]] = []
    for image in getattr(sheet, "_images", []) or []:
        try:
            row = image.anchor._from.row
        except Exception:  # noqa: BLE001 - anclaje no disponible
            row = None
        try:
            data = image._data()
        except Exception:  # noqa: BLE001 - imagen ilegible
            continue
        images.append((row, base64.b64encode(data).decode("ascii")))
    return images


def _sheet_td(cell, key: tuple[int, int], spans: dict[tuple[int, int], int]) -> str:
    """Una celda de la rejilla: respeta celdas combinadas, color de fondo y salto de línea."""
    value = "" if cell.value is None else html_escape(str(cell.value))
    span = spans.get(key)
    colspan = f' colspan="{span}"' if span else ""
    wrap = " wrap" if getattr(cell.alignment, "wrap_text", False) else ""
    fill = _cell_fill(cell)
    style = f' style="background:#{fill}"' if fill else ""
    return f"<td{colspan} class=\"{wrap.strip()}\"{style}>{value}</td>"


def _sheet_html(sheet, images: list[tuple[int, str]]) -> str:
    """Reconstruye una hoja como rejilla fiel: celdas (con color), combinaciones y figuras."""
    rows = list(sheet.iter_rows())
    if not rows:
        return '<div class="sheet-title">(hoja vacía)</div>'
    n_cols = max((len(row) for row in rows), default=1)

    spans: dict[tuple[int, int], int] = {}
    covered: set[tuple[int, int]] = set()
    for merged in sheet.merged_cells.ranges:
        top, left = merged.min_row - 1, merged.min_col - 1
        bottom, right = merged.max_row - 1, merged.max_col - 1
        spans[(top, left)] = right - left + 1
        for r in range(top, bottom + 1):
            for c in range(left, right + 1):
                if (r, c) != (top, left):
                    covered.add((r, c))

    by_row: dict[int, list[str]] = {}
    for anchor, b64 in images:
        by_row.setdefault(0 if anchor is None else anchor, []).append(b64)

    def image_row(b64: str) -> str:
        return (f'<tr><td colspan="{max(n_cols, 1)}"><div class="doc-fig">'
                f'<img class="doc-img" src="data:image/png;base64,{b64}"/></div></td></tr>')

    parts = ['<div class="sheet-wrap"><table class="sheet"><tbody>']
    for index, row in enumerate(rows):
        for b64 in by_row.get(index, []):
            parts.append(image_row(b64))
        cells = [_sheet_td(cell, (index, col), spans)
                 for col, cell in enumerate(row) if (index, col) not in covered]
        parts.append("<tr>" + "".join(cells) + "</tr>")
    for index in sorted(key for key in by_row if key >= len(rows)):
        for b64 in by_row[index]:
            parts.append(image_row(b64))
    parts.append("</tbody></table></div>")
    return "".join(parts)


def _xlsx_to_sheets(xlsx_bytes: bytes) -> list[dict]:
    """Reconstruye el ``.xlsx`` real: una entrada por hoja (sección) con tablas y figuras."""
    import openpyxl

    workbook = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
    sheets: list[dict] = []
    for sheet in workbook.worksheets:
        images = _sheet_images(sheet)
        non_empty = sum(1 for row in sheet.iter_rows(values_only=True)
                        if any(value is not None for value in row))
        sheets.append({
            "title": sheet.title,
            "html": _sheet_html(sheet, images),
            "n_rows": non_empty,
            "n_images": len(images),
        })
    return sheets


def _render_pdf_preview(docx_html: str | None) -> None:
    if docx_html is None:
        st.error("No se pudo reconstruir la vista del documento.")
        return
    _html_viewer(f'<div class="doc-page">{docx_html}</div>')


def _render_word_preview(docx_html: str | None) -> None:
    if docx_html is None:
        st.error("No se pudo reconstruir la vista del documento.")
        return
    _html_viewer(f'<div class="doc-page">{docx_html}</div>')


def _render_excel_preview(reports: dict[str, bytes]) -> None:
    try:
        sheets = _xlsx_preview(reports["excel"])
    except Exception as exc:  # noqa: BLE001 - se muestra el fallo real de lectura
        st.error(f"No se pudo previsualizar el Excel: {exc}")
        return
    if not sheets:
        st.info("El libro no contiene hojas.")
        return
    sheet_tabs = st.tabs([sheet["title"] for sheet in sheets])
    for tab, sheet in zip(sheet_tabs, sheets):
        with tab:
            meta = f"{sheet['n_rows']} filas con contenido"
            if sheet["n_images"]:
                meta += f" · {sheet['n_images']} figuras (600 ppp)"
            st.caption(meta)
            _html_viewer(sheet["html"])


def _render_individual_downloads(blocks: list[dict]) -> None:
    """Descargas granulares: cada tabla como Excel y cada figura como PNG 600 ppp."""
    tables = [b for b in blocks if b["type"] == "table"]
    figures = [b for b in blocks if b["type"] == "figure"]
    st.caption(
        f"{len(tables)} tablas (Excel) y {len(figures)} figuras (PNG · 600 ppp) individuales, "
        "generadas desde los mismos artefactos reales del motor."
    )
    for index, block in enumerate(tables, start=1):
        L.table_card(
            block["df"], filename=f"reporte_tabla_{index}.xlsx",
            title=block["caption"], key=f"rep_tbl_{index}",
        )
    for index, block in enumerate(figures, start=1):
        path = Path(block["path"])
        if not path.exists():
            continue
        st.markdown(f"**{block['caption']}**")
        st.image(str(path), use_container_width=True)
        st.download_button(
            "⬇️ Descargar figura (PNG · 600 ppp)", path.read_bytes(), file_name=path.name,
            mime="image/png", key=f"rep_fig_{index}",
        )


# ------------------------------------------------------------------------- n8n
def _render_n8n() -> None:
    with st.expander("Enviar el reporte por n8n (opcional)"):
        st.caption("Orquestación de flujos humanos: n8n genera el reporte y devuelve un enlace de descarga.")
        n8n = N8NClient()
        col_a, col_b = st.columns([2, 1])
        with col_a:
            report_label = st.selectbox("Tipo de reporte", list(REPORT_TYPES))
            recipients = st.text_input("Destinatarios (separados por coma)", value="security@example.com")
        with col_b:
            send_slack = st.checkbox("Notificar por Slack", value=False)
            send_email = st.checkbox("Notificar por email", value=True)

        params = {
            "include_figures": True,
            "recipients": [r.strip() for r in recipients.split(",") if r.strip()],
            "notify": {"slack": send_slack, "email": send_email},
            "model": st.session_state.get("active_model_label", settings.active_model),
        }

        if st.button("Enviar solicitud a n8n", type="primary", use_container_width=True):
            result = n8n.request_report_sync(REPORT_TYPES[report_label], params)
            if result.get("ok"):
                st.session_state["report_result"] = result.get("data") or {}
                st.success("Solicitud enviada a n8n.")
            else:
                st.error(f"n8n no aceptó la solicitud: {result.get('error')}")

        result = st.session_state.get("report_result")
        if result:
            download_url = result.get("download_url") or result.get("url")
            if download_url:
                st.link_button("Descargar reporte", download_url)
            else:
                st.info("n8n procesará la solicitud de forma asíncrona; el enlace llegará cuando esté listo.")


# ------------------------------------------------------------------------ render
def render() -> None:
    st.subheader("Reportes · resumen ejecutivo precargado y descarga multi-formato")
    st.caption(
        "Datos 100 % reales de `results/`: Word, PDF y Excel, con previsualización fiel en pantalla. "
        "Reiniciar la página no regenera ni reentrena nada."
    )

    signature = _signature()
    try:
        blocks = _blocks(signature)
        reports = _reports(signature)
    except Exception as exc:  # noqa: BLE001 - se muestra el fallo real de generación
        st.error(f"No se pudieron construir los reportes: {exc}")
        return

    col_preview, col_side = st.columns([3, 2], gap="large")
    with col_preview:
        st.markdown("### Previsualización del reporte")
        st.caption(
            "Mini pantalla con scroll: se muestra el **documento real** tal cual se descarga "
            "(no un volcado de texto). Elige el formato."
        )
        try:
            docx_html = _docx_preview_html(reports["word"])
        except Exception:  # noqa: BLE001 - se muestra el fallo en cada pestaña
            docx_html = None
        preview_tabs = st.tabs(["📄 PDF", "📝 Word", "📊 Excel"])
        with preview_tabs[0]:
            _render_pdf_preview(docx_html)
        with preview_tabs[1]:
            _render_word_preview(docx_html)
        with preview_tabs[2]:
            _render_excel_preview(reports)
    with col_side:
        _render_downloads(reports)
        st.divider()
        st.markdown("#### Contenido del reporte")
        st.markdown(
            "1. Resumen ejecutivo\n"
            "2. Datos y análisis exploratorio (EDA)\n"
            "3. Entrenamiento\n"
            "4. Hiperparámetros (Optuna)\n"
            "5. Selección del mejor modelo\n"
            "6. Validación cruzada (anidada)\n"
            "7. Pruebas estadísticas\n"
            "8. Limitaciones y trabajo futuro"
        )

    st.divider()
    with st.expander("Descargar tablas y figuras individuales (Excel · PNG 600 ppp)"):
        _render_individual_downloads(blocks)
    st.divider()
    _render_n8n()
