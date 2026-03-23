"""User preference model — hybrid explicit + implicit preference tracking.

Design rationale (see ARCHITECTURE.md):
- Explicit preferences: users can declare preferred genres / tags.
- Implicit preferences: system records derived signals (borrow history genre
  counts, average ratings by genre) that feed the recommendation engine.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # "explicit" = user-declared, "implicit" = system-derived
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="explicit")

    # The preference key: e.g. "genre", "author", "tag"
    category: Mapped[str] = mapped_column(String(64), nullable=False)

    # The preference value: e.g. "science-fiction", "Isaac Asimov"
    value: Mapped[str] = mapped_column(String(256), nullable=False)

    # Weight / affinity score (higher = stronger preference, 0.0-1.0)
    weight: Mapped[float] = mapped_column(Float, default=1.0)

    # Optional extra info (JSON-like notes)
    extra_data: Mapped[str | None] = mapped_column(Text)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = relationship("User", back_populates="preferences")
