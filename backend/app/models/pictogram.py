import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    Base,
    DefaultFlagsMixin,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Pictogram(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, DefaultFlagsMixin, Base):
    """A symbol in the catalog. `source` and `license` must say where the symbol really comes from."""

    __tablename__ = "pictograms"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('catalog','pending','approved','rejected')", name="pictogram_review"
        ),
        Index("ix_pictograms_keywords", "keywords", postgresql_using="gin"),
    )

    child_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    review_status: Mapped[str] = mapped_column(String(16), server_default="catalog")
    object_key: Mapped[str | None] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    manifest: Mapped[dict | None] = mapped_column(JSONB)
    label: Mapped[str] = mapped_column(String(120), index=True)
    language: Mapped[str] = mapped_column(String(16), default="en", server_default="en")
    # Placeholder rendering until a licensed symbol set is integrated: a Unicode character.
    glyph: Mapped[str | None] = mapped_column(String(16))
    # Relative path to a locally hosted image, if any. Never a fabricated external URL.
    image_path: Mapped[str | None] = mapped_column(String(255))
    alt_text: Mapped[str | None] = mapped_column(String(255))
    keywords: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), default=list, server_default=text("'{}'")
    )
    source: Mapped[str] = mapped_column(String(64))
    license: Mapped[str] = mapped_column(String(255))
