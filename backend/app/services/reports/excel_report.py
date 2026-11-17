from __future__ import annotations

from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

SEVERITY_FILL = {
    "critical": PatternFill("solid", fgColor="FECACA"),
    "high": PatternFill("solid", fgColor="FED7AA"),
    "medium": PatternFill("solid", fgColor="FEF08A"),
    "low": PatternFill("solid", fgColor="D9F99D"),
}


def generate_excel_report(findings: list[dict], output_path: str, meta: dict | None = None) -> str:
    """Genera el listado de hallazgos en Excel (.xlsx)."""
    meta = meta or {}
    wb = Workbook()

    ws = wb.active
    ws.title = "Hallazgos"
    headers = [
        "ID", "Severidad", "Tipo", "Categoría", "Confianza", "Fuente", "Estado",
        "Ubicación", "Extracto (ofuscado)", "Detectado",
    ]
    ws.append(headers)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1E293B")
    for col in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for f in findings:
        ws.append([
            f.get("id"),
            f.get("severity"),
            f.get("data_type"),
            f.get("category"),
            f.get("confidence"),
            f.get("source"),
            f.get("status"),
            f.get("file_path"),
            f.get("snippet"),
            str(f.get("detected_at") or ""),
        ])
        row_idx = ws.max_row
        fill = SEVERITY_FILL.get(f.get("severity", ""))
        if fill:
            ws.cell(row=row_idx, column=2).fill = fill

    widths = [8, 12, 22, 14, 10, 16, 16, 55, 40, 26]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    ws.freeze_panes = "A2"

    resumen = wb.create_sheet("Resumen")
    resumen.append(["Métrica", "Valor"])
    resumen.append(["Organización", meta.get("organization", "—")])
    resumen.append(["Generado (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")])
    resumen.append(["Total hallazgos", len(findings)])
    for sev in ("critical", "high", "medium", "low"):
        resumen.append([sev.capitalize(), int((meta.get("summary") or {}).get(sev, 0))])
    resumen.column_dimensions["A"].width = 24
    resumen.column_dimensions["B"].width = 40

    wb.save(output_path)
    return output_path
