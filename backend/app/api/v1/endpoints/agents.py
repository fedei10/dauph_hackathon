from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai_engineering.context import Scope
from app.api.dependencies import CurrentUser, DbSession, PageDep
from app.models import AgentRunStatus
from app.repositories.agent_repository import AgentRepository
from app.schemas.common import ApiResponse, ErrorResponse, Page, ok, paginated
from app.services import agent_service, preference_service
from app.services.authorization import require_child_role

router = APIRouter(responses={i: {"model": ErrorResponse} for i in (400, 401, 403, 404, 409, 422)})


class Goal(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    child_id: UUID
    request_id: UUID | None = None
    goal: str = Field(min_length=1, max_length=1000)
    kind: Literal["practice", "routine"] = "practice"


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    draft_version: int = Field(ge=1, strict=True)
    feedback: str = Field("", max_length=1000)

    @field_validator("draft_version", mode="before")
    @classmethod
    def json_integer(cls, value):
        # JSON Schema integers include 1.0. Keep strict checking for bool and str.
        return int(value) if isinstance(value, float) and value.is_integer() else value


class Revision(Decision):
    feedback: str = Field(min_length=1, max_length=1000)


class MemoryReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "reject", "revoke"]


class PreferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_run_id: UUID
    topic: str
    aspect: str
    value: str
    status: str


@router.get("/children/{child_id}/memories", response_model=ApiResponse[list[PreferenceRead]])
async def memories(child_id: UUID, user: CurrentUser, db: DbSession):
    rows = await preference_service.list_entries(db, Scope(child_id, user.id))
    return ok([PreferenceRead.model_validate(row) for row in rows])


@router.post(
    "/children/{child_id}/memories/{memory_id}/review", response_model=ApiResponse[PreferenceRead]
)
async def review_memory(
    child_id: UUID, memory_id: UUID, body: MemoryReview, user: CurrentUser, db: DbSession
):
    row = await preference_service.review(db, Scope(child_id, user.id), memory_id, body.action)
    return ok(PreferenceRead.model_validate(row))


class Symbol(BaseModel):
    label: str
    pictogram_id: UUID | None
    glyph: str | None
    image_path: str | None
    source: str | None
    vocabulary_id: UUID | None = None


class Entry(Symbol):
    id: UUID | None = None
    english: str | None
    spoken: str
    audio_id: UUID | None = None
    audio_required: bool


class Proposal(Entry):
    french: str
    arabic: str
    category: str
    symbol: str
    reason: str
    position: int
    board_id: UUID | None
    new_board: bool


class StoryPage(Symbol):
    text: str
    word: str
    narration: str
    page_number: int
    audio_id: UUID | None = None


class Story(BaseModel):
    kind: Literal["story", "routine"] = "story"
    id: UUID
    title: str
    pages: list[StoryPage]


class Exercise(BaseModel):
    id: UUID
    exercise_type: str
    instruction: str
    choices: list[Symbol]
    target_word: str
    correct_choice_index: int
    hint_after_attempts: int
    show_answer_after_attempts: int
    audio_id: UUID | None = None


class Draft(BaseModel):
    objective: str
    decision_summary: str
    board_version: int | None
    reused_vocabulary: list[Entry]
    proposed_vocabulary: list[Proposal]
    stories: list[Story]
    exercises: list[Exercise]
    media_requirements: list[str]


class Issue(BaseModel):
    resource: str
    message: str


class Run(BaseModel):
    needs_revision: bool = False
    media_blocker: Literal["disabled", "zero_limit"] | None = None
    memory_cache_hits: int = 0
    issues: list[Issue] = Field(default_factory=list)
    repair_attempts: int | None = None
    run_id: UUID
    status: AgentRunStatus
    error: str | None
    draft_version: int | None = None
    draft_id: UUID | None = None
    approval_id: UUID | None = None
    plan: Draft | None = None


@router.post("/agents/plan", status_code=202, response_model=ApiResponse[Run])
async def plan(body: Goal, user: CurrentUser, db: DbSession):
    return ok(await agent_service.start(db, user, body), "Queued", 202)


@router.get("/agents/runs/{run_id}", response_model=ApiResponse[Run])
async def progress(run_id: UUID, user: CurrentUser, db: DbSession):
    return ok(await agent_service.access(db, user, run_id))


@router.post(
    "/agents/runs/{run_id}/complete-media", status_code=202, response_model=ApiResponse[Run]
)
async def complete_media(run_id: UUID, body: Decision, user: CurrentUser, db: DbSession):
    return ok(await agent_service.access(db, user, run_id, "complete-media", body), "Queued", 202)


@router.post("/agents/runs/{run_id}/approve", status_code=202, response_model=ApiResponse[Run])
async def approve(run_id: UUID, body: Decision, user: CurrentUser, db: DbSession):
    return ok(
        await agent_service.access(db, user, run_id, "approve", body), "Decision recorded", 202
    )


@router.post("/agents/runs/{run_id}/reject", status_code=202, response_model=ApiResponse[Run])
async def reject(run_id: UUID, body: Decision, user: CurrentUser, db: DbSession):
    return ok(
        await agent_service.access(db, user, run_id, "reject", body), "Decision recorded", 202
    )


@router.post("/agents/runs/{run_id}/revise", status_code=202, response_model=ApiResponse[Run])
async def revise(run_id: UUID, body: Revision, user: CurrentUser, db: DbSession):
    return ok(
        await agent_service.access(db, user, run_id, "revise", body), "Decision recorded", 202
    )


@router.get("/children/{child_id}/stories", response_model=ApiResponse[Page[Story]])
async def stories(child_id: UUID, user: CurrentUser, db: DbSession, params: PageDep):
    await require_child_role(db, user, child_id)
    items, total = await AgentRepository(db).published(child_id, "stories", params)
    return ok(paginated(items, total, params))


@router.get("/children/{child_id}/exercises", response_model=ApiResponse[Page[Exercise]])
async def exercises(child_id: UUID, user: CurrentUser, db: DbSession, params: PageDep):
    await require_child_role(db, user, child_id)
    items, total = await AgentRepository(db).published(child_id, "exercises", params)
    return ok(paginated(items, total, params))
