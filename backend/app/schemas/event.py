import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.event import CommunicationEventType

_EVENT_EXAMPLE = {
    "client_event_id": "a3f1c9e2-7b4d-4e8a-9c1f-2d3e4f5a6b7c",
    "child_id": "5a1c2b3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
    "event_type": "tile_tap",
    "occurred_at": "2026-12-12T09:15:00Z",
    "board_id": "3c2b1a09-8f7e-4d6c-9b5a-4e3d2c1b0a99",
    "tile_id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
    "device_id": "tablet-livingroom",
    "payload": {"spoken": True},
}


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [_EVENT_EXAMPLE]})

    client_event_id: str = Field(
        min_length=1,
        max_length=128,
        description="Generated once on the device (e.g. a UUID) and reused on every retry. "
        "Deduplication key together with child_id.",
    )
    child_id: uuid.UUID
    # Speech records are created only by the assessment and review endpoints.
    event_type: Literal[
        CommunicationEventType.TILE_TAP, CommunicationEventType.SENTENCE_SPOKEN,
        CommunicationEventType.SENTENCE_CLEARED, CommunicationEventType.BOARD_OPENED,
        CommunicationEventType.BOARD_CLOSED,
    ]
    occurred_at: datetime = Field(description="When it happened on the device; must include a timezone")
    board_id: uuid.UUID | None = None
    tile_id: uuid.UUID | None = Field(
        default=None, description="If set, board_id and vocabulary_id are filled from the tile"
    )
    vocabulary_id: uuid.UUID | None = None
    device_id: str | None = Field(default=None, max_length=128)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("client_event_id")
    @classmethod
    def _device_key(cls, value: str) -> str:
        if value.startswith(("speech:", "speech-review:")):
            raise ValueError("Reserved event identifier")
        return value

    @field_validator("occurred_at")
    @classmethod
    def _aware_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("occurred_at must include a timezone offset, e.g. 2026-12-12T09:15:00Z")
        return v.astimezone(UTC)


class EventBatchCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "events": [
                        _EVENT_EXAMPLE,
                        {
                            **_EVENT_EXAMPLE,
                            "client_event_id": "b4e2d0f3-8c5e-4f9b-0d2a-3e4f5a6b7c8d",
                            "event_type": "sentence_spoken",
                            "tile_id": None,
                            "payload": {"text": "نحب ماء"},
                        },
                    ]
                }
            ]
        },
    )

    events: list[EventCreate] = Field(min_length=1, max_length=500)


class EventResult(BaseModel):
    id: uuid.UUID
    client_event_id: str
    duplicate: bool = Field(description="True if this client_event_id was already recorded")


class EventBatchResult(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "accepted": 1,
                    "duplicates": 1,
                    "results": [
                        {
                            "id": "11112222-3333-4444-8555-666677778888",
                            "client_event_id": _EVENT_EXAMPLE["client_event_id"],
                            "duplicate": True,
                        },
                        {
                            "id": "99990000-aaaa-4bbb-8ccc-ddddeeeeffff",
                            "client_event_id": "b4e2d0f3-8c5e-4f9b-0d2a-3e4f5a6b7c8d",
                            "duplicate": False,
                        },
                    ],
                }
            ]
        }
    )

    accepted: int
    duplicates: int
    results: list[EventResult]
