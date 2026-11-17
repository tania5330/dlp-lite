from __future__ import annotations

from datetime import datetime, timezone

from docx import Document
from docx.shared import Pt, RGBColor


def generate_word_report(findings: list[dict], output_path: str, meta: dict | None = None) -> str:
    """Genera el informe ejecutivo en Word (.docx)."""
    meta = meta or {}
    summary = meta.get("summary") or {}
    doc = Document()
    doc.add_heading("DLP-lite · Informe ejecutivo", level=0)

    doc.add_paragraph(
        f"Generado: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC"
    )
    doc.add_paragraph(f"Organización: {meta.get('organization', '—')}")

    doc.add_heading("Resumen ejecutivo", level=1)
    total = len(findings)
    critical = int(summary.get("critical", 0))
    high = int(summary.get("high", 0))
    doc.add_paragraph(
        f"Se han registrado {total} hallazgos, de los cuales {critical} son críticos y "
        f"{high} de severidad alta. Los extractos mostrados están ofuscados conforme al RGPD/LOPDGDD."
    )

    table = doc.add_table(rows=1, cols=2)
    table.style = "Light Grid Accent 1"
    table.rows[0].cells[0].text = "Severidad"
    table.rows[0].cells[1].text = "Hallazgos"
    for sev in ("critical", "high", "medium", "low"):
        row = table.add_row().cells
        row[0].text = sev.capitalize()
        row[1].text = str(summary.get(sev, 0))

    doc.add_heading("Detalle de hallazgos", level=1)
    detail = doc.add_table(rows=1, cols=6)
    detail.style = "Light List Accent 1"
    headers = ["Severidad", "Tipo", "Categoría", "Ubicación", "Estado", "Extracto"]
    for i, h in enumerate(headers):
        detail.rows[0].cells[i].text = h

    for f in findings:
        cells = detail.add_row().cells
        cells[0].text = str(f.get("severity", ""))
        cells[1].text = str(f.get("data_type", ""))
        cells[2].text = str(f.get("category", ""))
        cells[3].text = str(f.get("file_path") or "")
        cells[4].text = str(f.get("status", ""))
        cells[5].text = str(f.get("snippet") or "")
        if f.get("severity") == "critical":
            for cell in cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.color.rgb = RGBColor(0xDC, 0x26, 0x26)
                        run.font.size = Pt(8)

    doc.save(output_path)
    return output_path
