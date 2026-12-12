import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.child import ChildAccessRole


class ChildCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "display_name": "Adam",
                    "birth_year": 2019,
                    "primary_language": "aeb",
                    "communication_level": "emerging",
                    "preferences": {"voice": "default", "grid": "4x6"},
                }
            ]
        },
    )

    display_name: str = Field(min_length=1, max_length=80)
    birth_year: int | None = Field(default=None, ge=2000, le=2100)
    primary_language: str = Field(default="aeb", min_length=2, max_length=16)
    communication_level: str | None = Field(default=None, max_length=32)
    preferences: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = Field(default=None, max_length=2000)


class ChildUpdate(BaseModel):
    """Partial update: only the fields sent are changed."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"communication_level": "developing"}]},
    )

    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    birth_year: int | None = Field(default=None, ge=2000, le=2100)
    primary_language: str | None = Field(default=None, min_length=2, max_length=16)
    communication_level: str | None = Field(default=None, max_length=32)
    preferences: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ChildRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": "5a1c2b3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
                    "display_name": "Adam",
                    "birth_year": 2019,
                    "primary_language": "aeb",
                    "communication_level": "emerging",
                    "preferences": {"grid": "4x6"},
                    "notes": None,
                    "role": "owner",
                    "created_at": "2026-12-12T10:00:00Z",
                    "updated_at": "2026-12-12T10:00:00Z",
                }
            ]
        },
    )

    id: uuid.UUID
    display_name: str
    birth_year: int | None
    primary_language: str
    communication_level: str | None
    preferences: dict[str, Any]
    notes: str | None
    role: ChildAccessRole = Field(description="The caller's role on this child")
    created_at: datetime
    updated_at: datetime
