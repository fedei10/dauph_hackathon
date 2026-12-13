"""Tool arguments never include the caller, grant or child ID."""

from dataclasses import dataclass
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from app.db.session import SessionLocal
from app.repositories.agent_repository import AgentRepository
from app.repositories.pictogram_repository import PictogramRepository
from app.schemas.common import PageParams
from app.schemas.pictogram import PictogramRead
from app.services import board_service, child_service, pictogram_service, speech_service
from app.services import speech_practice_service as practice
from app.services.authorization import EDIT_ROLES, require_child_role


class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Search(NoArgs):
    query: str = Field(min_length=1, max_length=80)


class Symbol(NoArgs):
    pictogram_id: UUID


class Speak(NoArgs):
    text: str = Field(min_length=1, max_length=2000)


TOOLS = {
    "get_child_profile": "Read language and communication level for this child.",
    "get_child_preferences": "Read communication preferences.",
    "get_active_goals": "List active goal titles.",
    "get_communication_history": "Read last 30 communication events without free text.",
    "get_exercise_history": "Read last 30 exercise attempts and scores.",
    "get_existing_vocabulary": "List available Derja words and symbol IDs.",
    "search_vocabulary": "Find available words by Derja or English gloss.",
    "get_communication_board": "Inspect the starter board positions and labels.",
    "get_board_capacity": "List free starter board slots without moving tiles.",
    "search_pictograms": "Find candidate symbols by multilingual label, keyword, category or slug.",
    "get_pictogram": "Read a catalog symbol by its UUID.",
    "get_vocabulary_usage": "Count events by vocabulary ID.",
    "get_activity_statistics": "Count communication events by type.",
    "get_exercise_statistics": "Count exercise attempts and completed sessions, with mean recorded score.",
    "get_speech_practice_summary": "Per-word speech practice: tries, recognized, close, other word, unclear, spaced-repetition box, caregiver confirmations. Counts only.",
}
SPEECH = {
    "generate_speech_audio": "Synthesize an approved Derja utterance.",
    "get_cached_audio": "Check the local cache for approved speech.",
}


@dataclass(frozen=True)
class Scope:
    child: UUID
    actor: UUID

    async def authorize(self, db, lock=False):
        user = await AgentRepository(db).actor(self.actor, self.child, lock)
        await require_child_role(db, user, self.child, EDIT_ROLES)
        return user

    def tools(self, *, audio=False):
        def build(name, description):
            schema = (
                Speak
                if audio
                else Search
                if name.startswith("search_")
                else Symbol
                if name == "get_pictogram"
                else NoArgs
            )

            async def invoke(**kw) -> dict:
                async with SessionLocal() as db:
                    user = await self.authorize(db)
                    if not audio:
                        return {"data": jsonable_encoder(await self.read(db, user, name, **kw))}
                key = speech_service.cache_key(kw["text"])
                info = {}
                if name == "generate_speech_audio":
                    key = await speech_service.synthesize(kw["text"], metrics=info)
                return {
                    "key": key if speech_service.path_for(key).exists() else None,
                    "metrics": info,
                }

            return StructuredTool.from_function(
                coroutine=invoke, name=name, description=description, args_schema=schema
            )

        return {n: build(n, d) for n, d in (SPEECH if audio else TOOLS).items()}

    async def read(self, db, user, name, query="", pictogram_id=None):
        repo = AgentRepository(db)
        if name in ("get_child_profile", "get_child_preferences"):
            child = await child_service.get_child(db, user, self.child)
            if name == "get_child_preferences":
                return {
                    key: child.preferences[key]
                    for key in ("voice", "grid", "language", "communication", "tutor")
                    if key in child.preferences
                }
            return {"language": child.primary_language, "level": child.communication_level}
        if name in ("get_communication_board", "get_board_capacity"):
            boards, _ = await board_service.list_boards(
                db, user, self.child, PageParams(page_size=1)
            )
            if not boards:
                return {"free": [], "tiles": []}
            board, tiles = await board_service.get_board(db, user, boards[0].id)
            gaps = sorted(set(range(board.capacity)) - {t.position for t in tiles})
            return {
                "board_id": board.id,
                "version": board.version,
                "free": gaps,
                "tiles": [[t.position, t.vocabulary.text] for t in tiles]
                if name == "get_communication_board"
                else [],
            }
        if name in ("get_existing_vocabulary", "search_vocabulary"):
            return [
                {"id": v.id, "label": v.text, "english": v.gloss_en, "pictogram_id": v.pictogram_id}
                for v in (await repo.vocabulary(self.child)).values()
                if query.casefold() in (v.text + " " + (v.gloss_en or "")).casefold()
            ]
        if name == "search_pictograms":
            items, _ = await pictogram_service.search(db, query, PageParams(page_size=8))
            return [PictogramRead.model_validate(p) for p in items]
        if name == "get_pictogram":
            item = await PictogramRepository(db).get_by_id(pictogram_id)
            return (
                PictogramRead.model_validate(item)
                if pictogram_service.usable(item, self.child)
                else None
            )
        if name == "get_speech_practice_summary":
            return await practice.summary(db, self.child)
        return await repo.activity(self.child, name)
