from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import CurrentUser, DbSession
from app.core.exceptions import NotFoundError
from app.models import AudioAsset
from app.repositories.agent_repository import AgentRepository
from app.schemas.common import ApiResponse, ok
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
