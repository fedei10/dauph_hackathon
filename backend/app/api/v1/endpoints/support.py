from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.ai_engineering.context import Scope
from app.api.dependencies import CurrentUser, DbSession
from app.schemas.common import ApiResponse, ok
from app.services import support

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
