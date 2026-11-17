from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RepositoryConfig(Base):
    __tablename__ = "repository_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)

    cron_expression: Mapped[str] = mapped_column(String(80), default="0 */6 * * *")
    window_start_hour: Mapped[int] = mapped_column(Integer, default=1)
    window_end_hour: Mapped[int] = mapped_column(Integer, default=6)
    rate_limit_files_per_min: Mapped[int] = mapped_column(Integer, default=120)
    max_file_size_mb: Mapped[int] = mapped_column(Integer, default=50)
    ocr_dpi: Mapped[int] = mapped_column(Integer, default=200)
    ocr_max_pages: Mapped[int] = mapped_column(Integer, default=30)
    semantic_threshold: Mapped[float] = mapped_column(Float, default=0.75)
    auto_quarantine: Mapped[bool] = mapped_column(Boolean, default=False)
    exclude_globs: Mapped[list] = mapped_column(JSON, default=list)
    include_extensions: Mapped[list] = mapped_column(
        JSON, default=lambda: [".pdf", ".docx", ".xlsx", ".csv", ".txt"]
    )
    custom_regex: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    repository = relationship("Repository", back_populates="config")
