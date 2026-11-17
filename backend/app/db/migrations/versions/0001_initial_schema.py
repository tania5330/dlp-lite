"""initial schema

Revision ID: 0001
Revises:
Create Date: 2025-10-13
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
                CREATE EXTENSION IF NOT EXISTS vector;
            END IF;
        END $$;
    """)
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), unique=True, nullable=False),
        sa.Column("slug", sa.String(80), unique=True, nullable=False),
        sa.Column("org_type", sa.String(30), nullable=False, server_default="pyme"),
        sa.Column("timezone", sa.String(50), server_default="Europe/Madrid"),
        sa.Column("is_active", sa.Boolean, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(50), unique=True, nullable=False),
        sa.Column("description", sa.String(200)),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(200), unique=True, nullable=False),
        sa.Column("username", sa.String(80), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("is_active", sa.Boolean, server_default=sa.true()),
        sa.Column("is_superadmin", sa.Boolean, server_default=sa.false()),
        sa.Column("failed_attempts", sa.Integer, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), index=True),
        sa.Column("refresh_token_hash", sa.String(128), unique=True, index=True),
        sa.Column("ip", sa.String(45)),
        sa.Column("user_agent", sa.String(300)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "repositories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("base_path", sa.String(500), nullable=False),
        sa.Column("is_active", sa.Boolean, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "repository_configs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("repository_id", sa.Integer, sa.ForeignKey("repositories.id", ondelete="CASCADE"), index=True),
        sa.Column("cron_expression", sa.String(80), server_default="0 */6 * * *"),
        sa.Column("window_start_hour", sa.Integer, server_default="1"),
        sa.Column("window_end_hour", sa.Integer, server_default="6"),
        sa.Column("rate_limit_files_per_min", sa.Integer, server_default="120"),
        sa.Column("max_file_size_mb", sa.Integer, server_default="50"),
        sa.Column("ocr_dpi", sa.Integer, server_default="200"),
        sa.Column("ocr_max_pages", sa.Integer, server_default="30"),
        sa.Column("semantic_threshold", sa.Float, server_default="0.75"),
        sa.Column("auto_quarantine", sa.Boolean, server_default=sa.false()),
        sa.Column("exclude_globs", sa.JSON, server_default="[]"),
        sa.Column("include_extensions", sa.JSON, server_default='[".pdf",".docx",".xlsx",".csv",".txt"]'),
        sa.Column("custom_regex", sa.JSON, server_default="[]"),
        sa.Column("is_active", sa.Boolean, server_default=sa.true()),
    )

    op.create_table(
        "files",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column("repository_id", sa.Integer, sa.ForeignKey("repositories.id", ondelete="CASCADE")),
        sa.Column("path", sa.Text, nullable=False),
        sa.Column("hash", sa.String(64)),
        sa.Column("size", sa.BigInteger, server_default="0"),
        sa.Column("last_modified", sa.DateTime(timezone=True)),
        sa.Column("scan_status", sa.String(30), server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("repository_id", "path", name="uq_file_repo_path"),
    )

    op.create_table(
        "data_findings",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("file_id", sa.BigInteger, sa.ForeignKey("files.id", ondelete="CASCADE"), index=True),
        sa.Column("data_type", sa.String(50), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("confidence", sa.Float, server_default="0.0"),
        sa.Column("snippet", sa.Text),
        sa.Column("source", sa.String(20), server_default="regex"),
        sa.Column("status", sa.String(30), server_default="open"),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("severity IN ('low','medium','high','critical')", name="chk_severity"),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="chk_confidence"),
    )

    op.create_table(
        "remediation_actions",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("data_findings.id", ondelete="CASCADE"), index=True),
        sa.Column("action_type", sa.String(30), nullable=False),
        sa.Column("details", sa.Text),
        sa.Column("actor_username", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "feature_flags",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE"), index=True),
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("value", sa.JSON, nullable=False),
        sa.Column("description", sa.String(300)),
        sa.Column("updated_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "key", name="uq_flag_org_key"),
    )

    op.create_table(
        "false_positives",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE"), index=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("data_findings.id", ondelete="SET NULL")),
        sa.Column("data_type", sa.String(50), index=True),
        sa.Column("pattern", sa.Text),
        sa.Column("reason", sa.Text),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("hits", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("username", sa.String(80)),
        sa.Column("module", sa.String(50)),
        sa.Column("action", sa.String(30)),
        sa.Column("method", sa.String(10)),
        sa.Column("path", sa.String(300)),
        sa.Column("query", sa.String(500)),
        sa.Column("status_code", sa.Integer),
        sa.Column("ip", sa.String(45)),
        sa.Column("user_agent", sa.String(300)),
        sa.Column("request_id", sa.String(64)),
        sa.Column("duration_ms", sa.Float),
        sa.Column("error", sa.Text),
        sa.Column("extra", sa.JSON, server_default="{}"),
        sa.Column("prev_hash", sa.String(64), nullable=False),
        sa.Column("entry_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "dlq",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("task", sa.String(120)),
        sa.Column("payload", sa.JSON),
        sa.Column("error", sa.Text),
        sa.Column("retries", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "scan_runs",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("repository_id", sa.Integer, sa.ForeignKey("repositories.id", ondelete="CASCADE"), index=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("files_processed", sa.Integer, server_default="0"),
        sa.Column("status", sa.String(30), server_default="running"),
    )

    op.create_table(
        "reports",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("url", sa.Text),
        sa.Column("filters", sa.JSON, server_default="{}"),
        sa.Column("error", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    for table in [
        "reports", "scan_runs", "dlq", "audit_log", "false_positives",
        "feature_flags", "remediation_actions", "data_findings", "files",
        "repository_configs", "repositories", "user_sessions", "user_roles",
        "users", "roles", "organizations",
    ]:
        op.drop_table(table)
