"""Book model — stores metadata, file reference, and AI-generated summary."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class Book(Base):
    __tablename__ = "books"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    author: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    isbn: Mapped[str | None] = mapped_column(String(20), unique=True)
    genre: Mapped[str | None] = mapped_column(String(128))
    tags: Mapped[list[str] | None] = mapped_column(ARRAY(String), default=list)
    description: Mapped[str | None] = mapped_column(Text)

    # File storage key returned by StorageProvider.save()
    file_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), default="pdf")  # pdf | txt

    # AI-generated fields
    ai_summary: Mapped[str | None] = mapped_column(Text)
    review_consensus: Mapped[str | None] = mapped_column(Text)

    # Library mechanics
    total_copies: Mapped[int] = mapped_column(Integer, default=1)
    available_copies: Mapped[int] = mapped_column(Integer, default=1)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    borrows = relationship("BorrowRecord", back_populates="book", lazy="selectin")
    reviews = relationship("Review", back_populates="book", lazy="selectin")
