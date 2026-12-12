import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum


class AgentRunStatus(StrEnum):
    AWAITING_APPROVAL = "awaiting_approval"
    PUBLISHING = "publishing"
    COMPLETED = "completed"
    REJECTED = "rejected"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalSubjectType(StrEnum):
    LEARNING_PLAN = "learning_plan"
    SOCIAL_STORY = "social_story"
    EXERCISE = "exercise"
    VOCABULARY = "vocabulary"
    BOARD_CHANGE = "board_change"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AgentRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One execution of an agent workflow (LangGraph). LangSmith threads use the agent run UUID."""

    __tablename__ = "agent_runs"
    __table_args__ = (Index("ix_agent_runs_child_created", "child_id", "created_at"),)

    child_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE")
    )
    agent_name: Mapped[str] = mapped_column(String(80))
    thread_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    status: Mapped[AgentRunStatus] = mapped_column(
        str_enum(AgentRunStatus, "agent_run_status"),
        default=AgentRunStatus.QUEUED,
        server_default=AgentRunStatus.QUEUED.value,
    )
    input: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # Structured output, validated by the agent's Pydantic output schema before storage.
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    # Retain historical trace links on existing databases. New runs use their own UUID.
    opik_trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="agent_run", lazy="raise", passive_deletes=True
    )


class Approval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Human-in-the-loop decision on agent-produced content before it reaches the child."""

    __tablename__ = "approvals"
    __table_args__ = (
        Index("ix_approvals_subject", "subject_type", "subject_id"),
        # Only one open approval request per subject at a time.
        Index(
            "uq_approvals_pending_subject",
            "subject_type",
            "subject_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    subject_type: Mapped[ApprovalSubjectType] = mapped_column(
        str_enum(ApprovalSubjectType, "approval_subject_type")
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    status: Mapped[ApprovalStatus] = mapped_column(
        str_enum(ApprovalStatus, "approval_status"),
        default=ApprovalStatus.PENDING,
        server_default=ApprovalStatus.PENDING.value,
        index=True,
    )
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comment: Mapped[str | None] = mapped_column(Text)

    agent_run: Mapped[AgentRun | None] = relationship(back_populates="approvals", lazy="raise")
