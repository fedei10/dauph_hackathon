import uuid
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import (
    Base,
    DefaultFlagsMixin,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    str_enum,
)

if TYPE_CHECKING:
    from app.models.pictogram import Pictogram


class VocabularyCategory(StrEnum):
    CORE = "core"
    SOCIAL = "social"
    PEOPLE = "people"
    FOOD = "food"
    ACTIONS = "actions"
    FEELINGS = "feelings"
    PLACES = "places"
    QUESTIONS = "questions"
    TIME = "time"
    OTHER = "other"


class Vocabulary(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, DefaultFlagsMixin, Base):
    """A word or phrase. child_id NULL = shared vocabulary any board may use;
    otherwise it is personal to that child and only usable on that child's boards."""

    __tablename__ = "vocabulary"
    __table_args__ = (
        # NULLS NOT DISTINCT (Postgres 15+): two shared items with the same text also collide.
        UniqueConstraint(
            "child_id", "language", "text", postgresql_nulls_not_distinct=True
        ),
    )

    child_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(String(120))
    transliteration: Mapped[str | None] = mapped_column(String(120))
    gloss_fr: Mapped[str | None] = mapped_column(String(500))
    gloss_ar: Mapped[str | None] = mapped_column(String(500))
    gloss_en: Mapped[str | None] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(16), default="aeb", server_default="aeb")
    category: Mapped[VocabularyCategory] = mapped_column(
        str_enum(VocabularyCategory, "vocabulary_category"),
        default=VocabularyCategory.OTHER,
        server_default=VocabularyCategory.OTHER.value,
    )
    pictogram_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pictograms.id", ondelete="SET NULL"), index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    pictogram: Mapped["Pictogram | None"] = relationship(lazy="raise")
