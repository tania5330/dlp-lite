from __future__ import annotations

from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SEVERITY_COLOR = {
    "critical": colors.HexColor("#dc2626"),
    "high": colors.HexColor("#ea580c"),
    "medium": colors.HexColor("#d97706"),
    "low": colors.HexColor("#65a30d"),
}


def generate_pdf_report(findings: list[dict], output_path: str, meta: dict | None = None) -> str:
    """Genera el informe operacional en PDF con el detalle de los hallazgos."""
    meta = meta or {}
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        output_path, pagesize=landscape(A4),
        leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
        title="DLP-lite · Informe operacional",
    )
    story = [
        Paragraph("DLP-lite · Informe operacional de hallazgos", styles["Title"]),
        Paragraph(
            f"Generado: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC · "
            f"Organización: {meta.get('organization', '—')} · Total: {len(findings)} hallazgos",
            styles["Normal"],
        ),
        Spacer(1, 8 * mm),
    ]

    summary = meta.get("summary") or {}
    if summary:
        rows = [["Severidad", "Hallazgos"]]
        for sev in ("critical", "high", "medium", "low"):
            rows.append([sev.capitalize(), str(summary.get(sev, 0))])
        t = Table(rows, colWidths=[60 * mm, 35 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story += [t, Spacer(1, 8 * mm)]

    header = ["ID", "Severidad", "Tipo", "Categoría", "Ubicación", "Fuente", "Estado", "Extracto (ofuscado)"]
    data = [header]
    for f in findings:
        data.append([
            str(f.get("id", "")),
            str(f.get("severity", "")),
            str(f.get("data_type", "")),
            str(f.get("category", "")),
            _truncate(str(f.get("file_path") or ""), 60),
            str(f.get("source", "")),
            str(f.get("status", "")),
            _truncate(str(f.get("snippet") or ""), 40),
        ])

    table = Table(data, repeatRows=1, colWidths=[
        12 * mm, 22 * mm, 30 * mm, 25 * mm, 70 * mm, 22 * mm, 26 * mm, 50 * mm,
    ])
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for i, f in enumerate(findings, start=1):
        color = SEVERITY_COLOR.get(f.get("severity", ""))
        if color:
            style.append(("TEXTCOLOR", (1, i), (1, i), color))
    table.setStyle(TableStyle(style))
    story.append(table)

    doc.build(story)
    return output_path


def _truncate(value: str, size: int) -> str:
    return value if len(value) <= size else value[: size - 1] + "…"
