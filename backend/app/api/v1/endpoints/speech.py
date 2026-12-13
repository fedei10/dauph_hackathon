from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import CurrentUser, DbSession
from app.core.exceptions import NotFoundError, UnprocessableError
from app.models import AudioAsset
from app.repositories.agent_repository import AgentRepository
from app.schemas.common import ApiResponse, ok
from app.schemas.speech_practice import PracticeResult, PracticeTarget
from app.services import speech_practice_service as practice
from app.services import speech_service as speech
from app.services.authorization import require_child_role

router = APIRouter()


class Generate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    child_id: UUID
    text: str = Field(min_length=1, max_length=2000)
    voice: str | None = None


class Audio(BaseModel):
    audio_id: UUID


@router.get("/voices", response_model=ApiResponse[list[str]])
async def voices(user: CurrentUser):
    return ok(speech.voices())


@router.post("/generate", response_model=ApiResponse[Audio])
async def generate(body: Generate, user: CurrentUser, db: DbSession):
    await require_child_role(db, user, body.child_id)
    await db.commit()
    key = await speech.synthesize(body.text, body.voice)
    await require_child_role(db, user, body.child_id)
    aid = await AgentRepository(db).grant(body.child_id, key)
    await db.commit()
    return ok({"audio_id": aid})


@router.get("/practice/{child_id}", response_model=ApiResponse[list[PracticeTarget]])
async def practice_plan(child_id: UUID, user: CurrentUser, db: DbSession):
    """Words to practise: approved-goal words first, then the board; easiest and least
    practised first. Any reader of the child."""
    return ok(await practice.plan(db, user, child_id))


@router.post(
    "/practice/{child_id}/attempts",
    response_model=ApiResponse[PracticeResult],
    openapi_extra={
        "requestBody": {
            "required": True,
            "description": "The browser recording as-is (WebM/Opus, Ogg, MP4/AAC, WAV or "
            "MP3), at most 1 MB; ffmpeg converts it to 16 kHz mono PCM.",
            "content": {"audio/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def practice_attempt(
    child_id: UUID,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    attempt_id: UUID,
    target: Annotated[str, Query(min_length=1, max_length=80)],
    vocabulary_id: UUID | None = None,
):
    """Checks one recording against the target word. The outcome is supportive feedback
    (recognized / close / uncertain / no_speech / too_quiet / too_short), not a pronunciation
    score. Audio is converted and analysed, never stored. Owner, caregiver or therapist."""
    if not request.headers.get("content-type", "").startswith("audio/"):
        raise UnprocessableError("Send the recording as audio")
    if int(request.headers.get("content-length") or 0) > practice.MAX_BYTES:
        raise UnprocessableError("Recording too long")
    audio = await request.body()
    return ok(await practice.attempt(db, user, child_id, attempt_id, target, vocabulary_id, audio))


@router.get(
    "/{audio_id}", response_class=FileResponse, responses={200: {"content": {"audio/mpeg": {}}}}
)
async def download(audio_id: UUID, user: CurrentUser, db: DbSession):
    asset = await db.get(AudioAsset, audio_id)
    if not asset:
        raise NotFoundError()
    await require_child_role(db, user, asset.child_id)
    path = speech.path_for(asset.cache_key)
    if not path.is_file():
        raise NotFoundError()
    return FileResponse(
        path, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"}
    )
