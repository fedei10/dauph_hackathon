"""Provider schemas have no optional fields. Checkpoints contain plain JSON only."""

from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field

from app.models.vocabulary import VocabularyCategory


class Output(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_min_length=1, str_max_length=500
    )


class Plan(Output):
    objective: str
    words: list[str] = Field(min_length=1, max_length=6)
    tasks: list[Literal["vocabulary", "story", "exercise"]] = Field(min_length=1)
    decision_summary: str


class Word(Output):
    label: str
    spoken: str
    arabic: str
    french: str
    english: str
    category: VocabularyCategory
    symbol: str
    reason: str


class Words(Output):
    items: list[Word]


class Page(Output):
    text: str
    narration: str
    word: str


class Story(Output):
    title: str
    pages: list[Page] = Field(min_length=2, max_length=6)


class Match(Output):
    instruction: str
    target: str
    choices: list[str] = Field(min_length=2, max_length=4)
    correct_choice_index: int


class Issue(TypedDict):
    resource: str
    message: str


class State(TypedDict, total=False):
    kind: Literal["practice", "routine"]
    run_id: str
    goal: str
    generation_revision: int
    version: int
    context: dict
    feedback: str
    requirements: dict
    plan: dict
    missing: list[str]
    retrieval: list[dict]
    words: list[dict]
    story: dict
    exercise: dict
    draft: dict
    errors: list[Issue]
    attempts: int
    repairs: dict[str, int]
    repair: str
    decision: str
    audio: dict[str, str]
    status: str
