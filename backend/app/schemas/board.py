import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.vocabulary import VocabularyCategory
from app.schemas.common import ORMModel

_BOARD_EXAMPLE = {
    "id": "3c2b1a09-8f7e-4d6c-9b5a-4e3d2c1b0a99",
    "child_id": "5a1c2b3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
    "name": "Adam — Derja starter board",
    "description": "24 core Tunisian Derja words",
    "language": "aeb",
    "grid_rows": 4,
    "grid_cols": 6,
    "version": 1,
    "is_default": True,
    "created_at": "2026-12-12T10:00:00Z",
    "updated_at": "2026-12-12T10:00:00Z",
}


class BoardSummary(ORMModel):
    model_config = ConfigDict(from_attributes=True, json_schema_extra={"examples": [_BOARD_EXAMPLE]})

    id: uuid.UUID
    child_id: uuid.UUID
    name: str
    description: str | None
    language: str
    grid_rows: int
    grid_cols: int
    version: int
    is_default: bool
    created_at: datetime
    updated_at: datetime


class TileRead(BaseModel):
    id: uuid.UUID
    position: int = Field(description="0-based slot index; row = position // grid_cols")
    row: int
    col: int
    vocabulary_id: uuid.UUID
    label_override: str | None
    background_color: str | None
    is_hidden: bool


class BoardRead(BoardSummary):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    **_BOARD_EXAMPLE,
                    "tiles": [
                        {
                            "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
                            "position": 0,
                            "row": 0,
                            "col": 0,
                            "vocabulary_id": "0f1e2d3c-4b5a-4968-8776-655443322110",
                            "label_override": None,
                            "background_color": None,
                            "is_hidden": False,
                        }
                    ],
                }
            ]
        }
    )

    tiles: list[TileRead]


class SnapshotPictogram(BaseModel):
    id: uuid.UUID
    slug: str
    glyph: str | None
    image_path: str | None
    alt_text: str | None
    source: str
    license: str


class SnapshotTile(BaseModel):
    tile_id: uuid.UUID
    position: int
    row: int
    col: int
    label: str = Field(description="label_override if set, otherwise the vocabulary text")
    vocabulary_id: uuid.UUID
    text: str
    transliteration: str | None
    gloss_en: str | None
    category: VocabularyCategory
    background_color: str | None
    is_hidden: bool
    pictogram: SnapshotPictogram | None


class BoardSnapshot(BaseModel):
    """Everything a device needs to render the board offline, in one payload."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "board_id": _BOARD_EXAMPLE["id"],
                    "child_id": _BOARD_EXAMPLE["child_id"],
                    "name": _BOARD_EXAMPLE["name"],
                    "language": "aeb",
                    "grid_rows": 4,
                    "grid_cols": 6,
                    "version": 1,
                    "generated_at": "2026-12-12T10:05:00Z",
                    "tiles": [
                        {
                            "tile_id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
                            "position": 0,
                            "row": 0,
                            "col": 0,
                            "label": "نحب",
                            "vocabulary_id": "0f1e2d3c-4b5a-4968-8776-655443322110",
                            "text": "نحب",
                            "transliteration": "n7eb",
                            "gloss_en": "I want",
                            "category": "core",
                            "background_color": None,
                            "is_hidden": False,
                            "pictogram": {
                                "id": "9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f",
                                "slug": "want",
                                "glyph": "🙋",
                                "image_path": None,
                                "alt_text": "Raised hand",
                                "source": "kelma-placeholder",
                                "license": "Placeholder Unicode character; not from a licensed symbol set",
                            },
                        }
                    ],
                }
            ]
        }
    )

    board_id: uuid.UUID
    child_id: uuid.UUID
    name: str
    language: str
    grid_rows: int
    grid_cols: int
    version: int
    generated_at: datetime
    tiles: list[SnapshotTile]
