from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RepositoryConfigIn(BaseModel):
    cron_expression: str = "0 */6 * * *"
    window_start_hour: int = Field(0, ge=0, le=23)
    window_end_hour: int = Field(23, ge=0, le=24)
    rate_limit_files_per_min: int = Field(120, ge=1)
    max_file_size_mb: int = Field(50, ge=1)
    ocr_dpi: int = Field(200, ge=72, le=600)
    ocr_max_pages: int = Field(30, ge=1)
    semantic_threshold: float = Field(0.75, ge=0, le=1)
    auto_quarantine: bool = False
    exclude_globs: list[str] = []
    include_extensions: list[str] = [".pdf", ".docx", ".xlsx", ".csv", ".txt"]
    custom_regex: list[dict] = []
    is_active: bool = True


class RepositoryConfigOut(RepositoryConfigIn):
    id: int
    repository_id: int

    model_config = {"from_attributes": True}


class RepositoryCreate(BaseModel):
    name: str
    type: str = "smb"
    base_path: str
    is_active: bool = True
    config: RepositoryConfigIn | None = None


class RepositoryUpdate(BaseModel):
    name: str | None = None
    base_path: str | None = None
    is_active: bool | None = None


class RepositoryOut(BaseModel):
    id: int
    name: str
    type: str
    base_path: str
    is_active: bool
    created_at: datetime
    config: RepositoryConfigOut | None = None

    model_config = {"from_attributes": True}


class ScanRunOut(BaseModel):
    id: int
    repository_id: int
    started_at: datetime
    finished_at: datetime | None
    files_processed: int
    status: str

    model_config = {"from_attributes": True}
