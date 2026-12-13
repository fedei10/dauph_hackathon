import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ORMModel


class PictogramCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    label: str = Field(min_length=1, max_length=120)
    language: str = "en"
    glyph: str | None = Field(default=None, max_length=16)
    image_path: str | None = Field(default=None, max_length=255)
    alt_text: str | None = Field(default=None, max_length=255)
    keywords: list[str] = Field(default_factory=list)
    source: str = Field(min_length=1, max_length=64)
    license: str = Field(min_length=1, max_length=255)
    is_default: bool = False
    can_delete: bool = True


class PictogramRead(ORMModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": "9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f",
                    "slug": "water",
                    "label": "water",
                    "language": "en",
                    "glyph": "💧",
                    "image_path": None,
                    "alt_text": "A water drop",
                    "keywords": ["drink", "thirsty"],
                    "source": "kelma-placeholder",
                    "license": "Placeholder Unicode character; not from a licensed symbol set",
                }
            ]
        },
    )

    id: uuid.UUID
    object_key: str | None = None
    review_status: str = "catalog"
    manifest: dict | None = None
    slug: str
    label: str
    language: str
    glyph: str | None
    image_path: str | None
    alt_text: str | None
    keywords: list[str]
    source: str
    license: str
