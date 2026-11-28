from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (
        UniqueConstraint("owner_id", "full_name", name="uq_repositories_owner_full_name"),
        Index("ix_repositories_owner_id", "owner_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(255), nullable=False, default="main")
    language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    languages: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    frameworks: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    analysis_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    symbols: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    dependencies: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    parse_errors: Mapped[int] = mapped_column(default=0, nullable=False)
    parsed_file_count: Mapped[int] = mapped_column(default=0, nullable=False)
    indexing_status: Mapped[str] = mapped_column(String(30), nullable=False, default="analyzed")
    file_count: Mapped[int] = mapped_column(default=0, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    github_html_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
