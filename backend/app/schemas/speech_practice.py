from typing import Literal
from uuid import UUID

from pydantic import BaseModel

# other_word: a different real word was clearly heard (the child hears the target again —
# never what was heard). uncertain: mumbled or unrelated sounds.
Outcome = Literal[
    "recognized", "close", "other_word", "uncertain", "no_speech", "too_quiet", "too_short"
]


class PracticeTarget(BaseModel):
    label: str
    vocabulary_id: UUID | None = None
    pictogram_id: UUID | None = None
    image_path: str | None = None
    glyph: str | None = None
    audio_id: UUID | None = None
    difficulty: Literal["word", "phrase"]
    from_goal: bool
    attempts: int = 0
    recognized: int = 0

    model_config = {
        "json_schema_extra": {
            "example": {
                "label": "ماء",
                "vocabulary_id": "c5c5e289-6687-4c2b-981b-96c643918a62",
                "pictogram_id": "b5625255-cc85-4d22-80a2-988e4e1a2659",
                "image_path": "pictograms/generated/d1c4.png",
                "glyph": None,
                "audio_id": "eccbd880-7bea-4a18-9e15-71f76464201b",
                "difficulty": "word",
                "from_goal": True,
                "attempts": 2,
                "recognized": 1,
            }
        }
    }


class AudioQuality(BaseModel):
    seconds: float
    peak_db: float
    clipped: float


class PracticeResult(BaseModel):
    attempt_id: UUID
    outcome: Outcome
    # "rules": exact match after spelling normalisation, or a quality check.
    # "ai": the LLM judge decided because the rules were unsure.
    judge: Literal["rules", "ai"]
    quality: AudioQuality
    next: PracticeTarget | None

    model_config = {
        "json_schema_extra": {
            "example": {
                "attempt_id": "0b7f1c52-6a0e-4c47-9a53-2f4f8f5b2d10",
                "outcome": "recognized",
                "judge": "ai",
                "quality": {"seconds": 1.8, "peak_db": -14.2, "clipped": 0.0},
                "next": None,
            }
        }
    }
