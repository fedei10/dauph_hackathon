import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin, str_enum


class CommunicationEventType(StrEnum):
    TILE_TAP = "tile_tap"
    SENTENCE_SPOKEN = "sentence_spoken"
    SENTENCE_CLEARED = "sentence_cleared"
    BOARD_OPENED = "board_opened"
    BOARD_CLOSED = "board_closed"
    # Speech practice outcome (label, outcome, the recogniser's top guess for caregiver
    # review). Never audio.
    SPEECH_ATTEMPT = "speech_attempt"
    # A caregiver's "did the child say it?" for one attempt. Append-only: the latest wins.
    SPEECH_REVIEW = "speech_review"


class CommunicationEvent(UUIDPrimaryKeyMixin, Base):
    """Append-only log of what the child did on a device. Never updated or soft-deleted.

    Deduplication: devices retry, so each event carries a device-generated `client_event_id`;
    (child_id, client_event_id) is unique and inserts use ON CONFLICT DO NOTHING."""

    __tablename__ = "communication_events"
    __table_args__ = (
        UniqueConstraint("child_id", "client_event_id"),
        Index("ix_communication_events_child_occurred", "child_id", "occurred_at"),
    )

    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE")
    )
    client_event_id: Mapped[str] = mapped_column(String(128))
    event_type: Mapped[CommunicationEventType] = mapped_column(
        str_enum(CommunicationEventType, "communication_event_type")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    board_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("communication_boards.id", ondelete="SET NULL")
    )
    tile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("board_tiles.id", ondelete="SET NULL")
    )
    vocabulary_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vocabulary.id", ondelete="SET NULL")
    )
    device_id: Mapped[str | None] = mapped_column(String(128))
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
