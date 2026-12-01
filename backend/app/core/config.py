from __future__ import annotations

import tempfile
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    environment: str = "development"
    dlp_domain: str | None = None
    dlp_origin: str | None = None
    dlp_admin_email: str = "admin@example.com"
    dlp_admin_password: str = "ChangeMe_2025!"
    dlp_internal_token: str = "internal"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "dlp"
    postgres_user: str = "dlp"
    postgres_password: str = "dlp"

    redis_url: str = "redis://localhost:6379/0"
    n8n_url: str = "http://localhost:5678"
    n8n_api_key: str = ""
    n8n_enabled: bool = False

    jwt_secret: str = "change-me"
    jwt_refresh_secret: str = "change-me-refresh"
    jwt_expires_min: int = 30
    jwt_refresh_days: int = 7
    jwt_algorithm: str = "HS256"

    langflow_url: str = "http://localhost:7860"
    langflow_api_key: str = ""
    langflow_flow_id: str = "classify_merged"
    langflow_timeout: int = 30

    llm_primary: str = "openai"
    llm_fallback: str = "local"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embeddings_model: str = "text-embedding-3-small"
    local_llm_url: str = "http://localhost:11434"
    local_llm_model: str = "llama3.1:8b"

    # Google Gemini (chatbot y transcripción de voz). Obtén la clave en
    # https://aistudio.google.com/app/apikey — se usa solo si está configurada.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    ocr_lang: str = "spa+eng"
    ocr_dpi: int = 200
    ocr_max_pages: int = 30

    # Rutas explícitas a binarios nativos de OCR (opcionales). Si se dejan
    # vacías, se auto-detectan los binarios portables de ``<repo>/tools`` o el PATH.
    tesseract_cmd: str | None = None
    poppler_path: str | None = None

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    alert_email_from: str | None = None
    alert_email_to: str | None = None
    slack_webhook_url: str | None = None
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    vault_addr: str | None = None
    vault_token: str | None = None
    vault_enabled: bool = False

    google_credentials_file: str | None = None
    google_drive_folder_id: str | None = None

    quarantine_dir: str = str(Path(tempfile.gettempdir()) / "dlp-lite" / "quarantine")
    reports_dir: str = str(Path(tempfile.gettempdir()) / "dlp-lite" / "reports")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
