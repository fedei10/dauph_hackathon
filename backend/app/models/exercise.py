import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum


class ExerciseType(StrEnum):
    PICTURE_CHOICE = "picture_choice"
    MATCHING = "matching"
    SEQUENCING = "sequencing"
    MODELING = "modeling"
    FREE_PRACTICE = "free_practice"


class ExerciseStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class Exercise(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "exercises"

    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    learning_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("learning_plans.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    exercise_type: Mapped[ExerciseType] = mapped_column(str_enum(ExerciseType, "exercise_type"))
    status: Mapped[ExerciseStatus] = mapped_column(
        str_enum(ExerciseStatus, "exercise_status"),
        default=ExerciseStatus.DRAFT,
        server_default=ExerciseStatus.DRAFT.value,
    )
    # Flexible per-type configuration (targets, distractors, prompts...).
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    sessions: Mapped[list["ExerciseSession"]] = relationship(
        back_populates="exercise", lazy="raise", passive_deletes=True
    )


class ExerciseSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exercise_sessions"
    __table_args__ = (
        CheckConstraint("score IS NULL OR (score >= 0 AND score <= 1)", name="score_range"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ended_after_started"),
    )

    exercise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), index=True
    )
    # Denormalized from the exercise so per-child progress queries skip a join.
    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    conducted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float | None] = mapped_column(Float)
    result: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    exercise: Mapped[Exercise] = relationship(back_populates="sessions", lazy="raise")
