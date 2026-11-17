# -*- coding: utf-8 -*-
"""Ensambla el artículo Q1 (PART1+PART2+PART3) en un documento .docx.

Salida por defecto: c:\\SOFTWARE\\SEGURIDAD\\Articulo_DLP-lite_Q1.docx
(carpeta raíz del proyecto, NO dentro de motor_ia).

Uso:
    python _build_article.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = Path(__file__).resolve().parent
OUT_PATH = Path(r"c:\SOFTWARE\SEGURIDAD\Articulo_DLP-lite_Q1.docx")

sys.path.insert(0, str(HERE))
from _article_content import PART1, PART2, PART3  # noqa: E402

BLOCKS = PART1 + PART2 + PART3

ACCENT = RGBColor(0x1F, 0x3A, 0x5F)   # azul oscuro institucional
GREY = RGBColor(0x55, 0x55, 0x55)


def _set_cell_bg(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _base_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
        st = doc.styles[name]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.color.rgb = ACCENT
        st.paragraph_format.space_before = Pt(14 if size >= 16 else 10)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)


def add_title(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(19)
    r.font.color.rgb = ACCENT
    p.paragraph_format.space_after = Pt(6)


def add_subtitle(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(12.5)
    r.font.color.rgb = GREY
    p.paragraph_format.space_after = Pt(10)


def add_auth(doc: Document, text: str) -> None:
    for i, line in enumerate(text.split("\n")):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line)
        r.font.size = Pt(9.5)
        r.font.color.rgb = GREY
        p.paragraph_format.space_after = Pt(1)


def add_para(doc: Document, text: str) -> None:
    doc.add_paragraph(text)


def add_bullets(doc: Document, items: list[str]) -> None:
    for it in items:
        p = doc.add_paragraph(it, style="List Bullet")
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(4)


def add_code(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(9)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")


def add_table(doc: Document, spec: dict) -> None:
    cap = doc.add_paragraph()
    cap.paragraph_format.space_before = Pt(8)
    cap.paragraph_format.space_after = Pt(3)
    rc = cap.add_run(spec["caption"])
    rc.italic = True
    rc.font.size = Pt(9.5)
    rc.font.color.rgb = GREY

    headers = spec["headers"]
    rows = spec["rows"]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = True

    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _set_cell_bg(hdr[i], "1F3A5F")

    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            r.font.size = Pt(8.5)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_figure(doc: Document, spec: dict) -> None:
    path = (HERE / spec["path"]).resolve()
    if not path.exists():
        p = doc.add_paragraph()
        r = p.add_run(f"[FIGURA NO DISPONIBLE: {spec['path']}]")
        r.italic = True
        r.font.color.rgb = GREY
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(path), width=Inches(spec.get("width_in", 5.0)))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    rc = cap.add_run(spec["caption"])
    rc.italic = True
    rc.font.size = Pt(9.5)
    rc.font.color.rgb = GREY


def add_refs(doc: Document, items: list[str]) -> None:
    for it in items:
        p = doc.add_paragraph(it)
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for r in p.runs:
            r.font.size = Pt(10)


def build() -> Path:
    doc = Document()
    _base_styles(doc)

    for kind, payload in BLOCKS:
        if kind == "title":
            add_title(doc, payload)
        elif kind == "subtitle":
            add_subtitle(doc, payload)
        elif kind == "auth":
            add_auth(doc, payload)
        elif kind == "h1":
            doc.add_heading(payload, level=1)
        elif kind == "h2":
            doc.add_heading(payload, level=2)
        elif kind == "h3":
            doc.add_heading(payload, level=3)
        elif kind == "p":
            add_para(doc, payload)
        elif kind == "bullet":
            add_bullets(doc, payload)
        elif kind == "code":
            add_code(doc, payload)
        elif kind == "table":
            add_table(doc, payload)
        elif kind == "figure":
            add_figure(doc, payload)
        elif kind == "refs":
            add_refs(doc, payload)
        elif kind == "pagebreak":
            doc.add_page_break()
        else:
            raise ValueError(f"Bloque desconocido: {kind!r}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    return OUT_PATH


if __name__ == "__main__":
    out = build()
    words = 0
    for kind, payload in BLOCKS:
        if isinstance(payload, str):
            words += len(payload.split())
        elif isinstance(payload, list):
            for x in payload:
                if isinstance(x, str):
                    words += len(x.split())
        elif isinstance(payload, dict):
            words += len(payload.get("caption", "").split())
            for r in payload.get("rows", []):
                words += sum(len(str(c).split()) for c in r)
    print(f"OK -> {out}")
    print(f"Bloques: {len(BLOCKS)} · palabras aprox. (cuerpo+títulos+tablas): {words}")
