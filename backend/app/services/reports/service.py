from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File
from app.models.finding import DataFinding
from app.models.organization import Organization
from app.services.reports.excel_report import generate_excel_report
from app.services.reports.pdf_report import generate_pdf_report
from app.services.reports.word_report import generate_word_report

GENERATORS = {
    "pdf": (generate_pdf_report, "pdf"),
    "word": (generate_word_report, "docx"),
    "excel": (generate_excel_report, "xlsx"),
}


async def collect_findings(db: AsyncSession, org_id: int, filters: dict | None = None) -> list[dict]:
    filters = filters or {}
    stmt = (
        select(DataFinding, File.path)
        .join(File, DataFinding.file_id == File.id)
        .where(File.organization_id == org_id)
    )
    if filters.get("severity"):
        stmt = stmt.where(DataFinding.severity == filters["severity"])
    if filters.get("status"):
        stmt = stmt.where(DataFinding.status == filters["status"])
    if filters.get("category"):
        stmt = stmt.where(DataFinding.category == filters["category"])
    rows = (await db.execute(stmt.order_by(DataFinding.severity, DataFinding.id.desc()).limit(5000))).all()
    return [
        {
            "id": f.id,
            "severity": f.severity,
            "data_type": f.data_type,
            "category": f.category,
            "confidence": f.confidence,
            "source": f.source,
            "status": f.status,
            "snippet": f.snippet,
            "file_path": path,
            "detected_at": f.detected_at.isoformat() if f.detected_at else None,
        }
        for f, path in rows
    ]


def summarize(findings: list[dict]) -> dict:
    summary = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in findings:
        sev = f.get("severity")
        if sev in summary:
            summary[sev] += 1
    return summary


async def render_report(
    db: AsyncSession, org_id: int, kind: str, output_path: str, filters: dict | None = None,
) -> str:
    findings = await collect_findings(db, org_id, filters)
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    meta = {"organization": org.name if org else "—", "summary": summarize(findings)}
    generator, _ext = GENERATORS[kind]
    return generator(findings, output_path, meta)
