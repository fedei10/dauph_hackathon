from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.ai_engineering.context import Scope
from app.api.dependencies import CurrentUser, DbSession
from app.schemas.common import ApiResponse, ok
from app.services import exercise_service, support

router = APIRouter(prefix="/children/{child_id}")


class Sentence(BaseModel):
    sentence: str = Field("", max_length=500)
    context: str = Field("", max_length=120)


class Suggestion(BaseModel):
    label: str
    vocabulary_id: UUID


class Report(BaseModel):
    counts: dict[str, int]
    summary: str
    next_goal: str | None


class RoundProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID
    exercise_id: UUID | None
    choice_count: StrictInt = Field(ge=2, le=4)
    correct_index: StrictInt = Field(ge=0)
    picks: list[StrictInt] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def check_picks(self):
        if self.correct_index >= self.choice_count or any(
            i < 0 or i >= self.choice_count for i in self.picks
        ):
            raise ValueError("Choice index out of range")
        if len(set(self.picks)) != len(self.picks) or self.correct_index in self.picks[:-1]:
            raise ValueError("Cannot select a disabled choice or continue after success")
        return self


@router.post("/exercise-sessions", response_model=ApiResponse[bool])
async def record_round(child_id: UUID, body: RoundProgress, user: CurrentUser, db: DbSession):
    await exercise_service.record_round(db, user, child_id, body)
    return ok(True)


class Adaptation(BaseModel):
    attempts: int
    completed: int
    hints: int
    proposed_choices: int | None


@router.get("/activity-report", response_model=ApiResponse[Report])
async def activity_report(child_id: UUID, user: CurrentUser):
    return ok(await support.report(user, child_id))


@router.post("/suggestions", response_model=ApiResponse[list[Suggestion]])
async def suggestions(child_id: UUID, body: Sentence, user: CurrentUser, db: DbSession):
    return ok(await support.suggestions(db, user, child_id, body.sentence, body.context))


@router.get("/tutor", response_model=ApiResponse[Adaptation])
async def tutor(child_id: UUID, user: CurrentUser):
    tools = Scope(child_id, user.id).tools()
    preferences = (await tools["get_child_preferences"].ainvoke({}))["data"]
    history = (await tools["get_exercise_history"].ainvoke({}))["data"]
    return ok(support.adapt(history, preferences.get("tutor")))
