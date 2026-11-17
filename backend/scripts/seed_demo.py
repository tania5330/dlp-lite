"""Genera datos de demostración para DLP-lite y ejecuta un escaneo real.

Crea una carpeta local con archivos que contienen PII, credenciales y datos
financieros, registra el repositorio, habilita los feature flags y lanza un
escaneo end-to-end para poblar el dashboard, hallazgos y cuarentena.

Uso:
    python -m scripts.seed_demo
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import delete, select

from app.core.feature_flags import FeatureFlagService
from app.db.session import SessionLocal
from app.models.file import File
from app.models.finding import DataFinding
from app.models.organization import Organization
from app.models.remediation import RemediationAction
from app.models.repository import Repository
from app.models.repository_config import RepositoryConfig
from app.models.scan_run import ScanRun
from app.models.user import User
from app.services.remediation.service import RemediationService
from app.services.scan_pipeline import run_scan

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo-data"

FILES: dict[str, str] = {
    "empresa/clientes.csv": (
        "nombre,dni,email,telefono,direccion,fecha_nacimiento,iban\n"
        "Ana Torres,12345678Z,ana.torres@example.com,+34612345678,"
        "Calle Mayor 45, 28013 Madrid,fecha de nacimiento: 14/03/1985,ES9121000418450200051332\n"
        "Luis Gómez,X1234567L,luis.gomez@example.com,699887766,"
        "Avenida de la Constitución 12, 41004 Sevilla,fecha de nacimiento: 02/11/1979,ES9121000418450200051332\n"
        "Marta Ruiz,87654321X,marta.ruiz@example.com,611223344,"
        "Paseo del Prado 8, 28014 Madrid,fecha de nacimiento: 30/06/1990,ES9121000418450200051332\n"
    ),
    "empresa/nominas_2025.txt": (
        "NOMINA MARZO 2025\n"
        "Empleado: Ana Torres\n"
        "Salario base: 2.400,00 EUR\n"
        "Retencion IRPF: 18%\n"
        "Liquido a percibir: 1.968,00 EUR\n"
        "Numero de cuenta: ES9121000418450200051332\n"
        "Tarjeta nomina: 4111 1111 1111 1111\n"
    ),
    "empresa/extracto_bancario_abril.txt": (
        "EXTRACTO DE CUENTA - Abril 2025\n"
        "Titular: Ana Torres\n"
        "Movimientos bancarios:\n"
        "01/04 Transferencia realizada -1.200,00\n"
        "05/04 Saldo disponible 8.400,00\n"
        "IBAN: ES9121000418450200051332\n"
    ),
    "it/config_servidor.txt": (
        "# Configuracion de produccion\n"
        "password: SuperSecret123!\n"
        "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\n"
        "GITHUB_TOKEN=ghp_1234567890abcdefghijklmnopqrstuvwxyz12\n"
        "GOOGLE_API_KEY=AIzaSyA1234567890abcdefghijklmnopqrstuv\n"
        "db_url = postgresql://admin:P@ssw0rd@db.internal:5432/clientes\n"
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEA1234567890abcdefghijklmnopqrstuvwxyz\n"
        "-----END RSA PRIVATE KEY-----\n"
    ),
    "it/notas_varios.txt": (
        "Documento sin datos sensibles. Reunion de equipo el lunes.\n"
        "Recordatorio: actualizar la politica de contraseñas.\n"
    ),
}


def write_demo_files() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    for rel, content in FILES.items():
        target = DEMO_DIR / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    print(f"[demo] Archivos creados en {DEMO_DIR}")


async def reset_repo_data(db, repo_id: int) -> None:
    """Borra hallazgos/acciones/archivos previos del repositorio demo (idempotencia)."""
    file_ids = (await db.execute(select(File.id).where(File.repository_id == repo_id))).scalars().all()
    if file_ids:
        finding_ids = (
            await db.execute(select(DataFinding.id).where(DataFinding.file_id.in_(file_ids)))
        ).scalars().all()
        if finding_ids:
            await db.execute(delete(RemediationAction).where(RemediationAction.finding_id.in_(finding_ids)))
            await db.execute(delete(DataFinding).where(DataFinding.id.in_(finding_ids)))
        await db.execute(delete(File).where(File.id.in_(file_ids)))
    await db.execute(delete(ScanRun).where(ScanRun.repository_id == repo_id))
    await db.commit()


async def seed() -> None:
    write_demo_files()
    async with SessionLocal() as db:
        org = (await db.execute(select(Organization).limit(1))).scalar_one_or_none()
        if org is None:
            print("[demo] No hay organización. Ejecute primero el bootstrap de la base de datos.")
            sys.exit(1)

        admin = (await db.execute(
            select(User).where(User.organization_id == org.id).limit(1)
        )).scalar_one_or_none()
        actor_id = admin.id if admin else 1

        flags = FeatureFlagService(db)
        for key, value in {
            "phase_f_enabled": True,
            "phase_l_enabled": True,
            "ocr_enabled": False,        # Tesseract es opcional; activar si está instalado
            "semantic_enabled": False,   # LangFlow no requerido para el demo
            "auto_quarantine": False,    # se cuarentena manualmente un archivo de ejemplo
            "notify_email": False,
            "false_positive_learning": True,
        }.items():
            await flags.set(org.id, key, value, actor_id)
        await db.commit()

        repo = (await db.execute(
            select(Repository).where(
                Repository.organization_id == org.id, Repository.name == "Demo Empresa"
            )
        )).scalar_one_or_none()
        if repo is None:
            repo = Repository(
                organization_id=org.id, name="Demo Empresa",
                type="local", base_path=str(DEMO_DIR),
            )
            db.add(repo)
            await db.flush()
            db.add(RepositoryConfig(
                repository_id=repo.id, auto_quarantine=False,
                include_extensions=[".pdf", ".docx", ".xlsx", ".csv", ".txt"],
            ))
            await db.commit()
            print(f"[demo] Repositorio creado (id={repo.id}) -> {DEMO_DIR}")
        else:
            print(f"[demo] Repositorio existente (id={repo.id})")

        await reset_repo_data(db, repo.id)

        run = await run_scan(db, repo.id)
        print(
            f"[demo] Escaneo {'completado' if run.status == 'completed' else run.status}: "
            f"archivos={run.files_processed} run_id={run.id}"
        )

        # Cuarentena de ejemplo: mueve el archivo con hallazgos críticos y marca
        # todos sus hallazgos como en cuarentena (coherencia archivo/hallazgos).
        row = (await db.execute(
            select(File.id, File.path, DataFinding.id)
            .join(DataFinding, DataFinding.file_id == File.id)
            .where(File.repository_id == repo.id, DataFinding.severity == "critical")
            .order_by(File.id)
            .limit(1)
        )).first()
        if row is not None:
            file_id, file_path, target_finding = row
            result = await RemediationService(db).quarantine_finding(
                target_finding, actor_id=actor_id, actor_username="system",
            )
            for f in (await db.execute(
                select(DataFinding).where(DataFinding.file_id == file_id)
            )).scalars():
                f.status = "quarantined"
            await db.commit()
            print(f"[demo] Cuarentena de ejemplo -> {file_path}: {result}")



if __name__ == "__main__":
    asyncio.run(seed())
