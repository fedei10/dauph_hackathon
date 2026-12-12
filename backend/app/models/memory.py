"""Reviewed AAC presentation preferences, independent of plan approval."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PreferenceMemory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "preference_memories"
    __table_args__ = (
        CheckConstraint(
            "topic in ('general','school','meals','play','dressing','discomfort')",
            name="memory_topic",
        ),
        CheckConstraint(
            "(aspect='matching' AND value in ('two_choices','four_choices')) OR "
            "(aspect='story_length' AND value in ('short_story','longer_story')) OR "
            "(aspect='perspective' AND value in ('first_person','third_person'))",
            name="memory_presentation",
        ),
        CheckConstraint(
            "status in ('pending','approved','rejected','revoked')", name="memory_status"
        ),
        Index(
            "uq_active_preference",
            "child_id",
            "topic",
            "aspect",
            unique=True,
            postgresql_where=text("status = 'approved'"),
        ),
        Index("uq_proposed_preference", "source_run_id", "topic", "aspect", unique=True),
    )
    child_id: Mapped[UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    source_run_id: Mapped[UUID] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"))
    topic: Mapped[str] = mapped_column(String(32))
    aspect: Mapped[str] = mapped_column(String(32))
    value: Mapped[str] = mapped_column(String(48))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
