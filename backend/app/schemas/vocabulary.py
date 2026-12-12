import uuid

from pydantic import BaseModel, Field

from app.models.vocabulary import VocabularyCategory
from app.schemas.common import ORMModel


class VocabularyCreate(BaseModel):
    text: str = Field(min_length=1, max_length=120)
    transliteration: str | None = Field(default=None, max_length=120)
    gloss_en: str | None = Field(default=None, max_length=120)
    language: str = "aeb"
    category: VocabularyCategory = VocabularyCategory.OTHER
    pictogram_id: uuid.UUID | None = None
    sort_order: int = 0
    is_default: bool = False
    can_delete: bool = True


class VocabularyRead(ORMModel):
    id: uuid.UUID
    child_id: uuid.UUID | None
    text: str
    transliteration: str | None
    gloss_en: str | None
    language: str
    category: VocabularyCategory
    pictogram_id: uuid.UUID | None
