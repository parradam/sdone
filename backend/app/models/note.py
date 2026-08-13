"""The interstitial journal note model."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base import Base
from app.db.types import UTCDateTime

MAX_BODY_LENGTH = 2000


class InterstitialNote(Base):
    """A single interstitial journal entry."""

    __tablename__ = "interstitial_notes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=lambda: datetime.now(UTC),
    )
    edited_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True, default=None)

    @validates("body")
    def _validate_body(self, key: str, value: str) -> str:  # noqa: ARG002
        trimmed = value.strip() if value else ""
        if not trimmed:
            msg = "Note body must not be empty."
            raise ValueError(msg)
        if len(trimmed) > MAX_BODY_LENGTH:
            msg = f"Note body exceeds maximum length of {MAX_BODY_LENGTH} characters."
            raise ValueError(msg)
        return trimmed
