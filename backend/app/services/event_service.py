"""Communication event ingestion: authorize, check references, then insert idempotently."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnprocessableError
from app.models.user import User
from app.repositories.board_repository import BoardRepository, TileRepository
from app.repositories.event_repository import EventKey, EventRepository
from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.event import EventCreate, EventResult
from app.services.authorization import RECORD_EVENT_ROLES, require_child_role
from app.services.vocabulary_service import ensure_vocabulary_belongs_to_child


def _bad(index: int, message: str) -> UnprocessableError:
    return UnprocessableError(f"events[{index}]: {message}", data={"index": index})


async def ingest_events(
    session: AsyncSession, user: User, events: list[EventCreate]
) -> list[EventResult]:
    """All-or-nothing: if any event is unauthorized or inconsistent, nothing is stored.
    Duplicates (same child_id + client_event_id, already stored or repeated within the batch)
    are not errors: they come back with duplicate=true and the id of the stored event."""
    for child_id in {e.child_id for e in events}:
        await require_child_role(session, user, child_id, RECORD_EVENT_ROLES)

    # Devices sync late: an event may reference a tile or board deleted since, so include those.
    tiles = await TileRepository(session).get_many(
        (e.tile_id for e in events if e.tile_id), include_deleted=True
    )
    boards = await BoardRepository(session).get_many(
        [e.board_id for e in events if e.board_id] + [t.board_id for t in tiles.values()],
        include_deleted=True,
    )
    vocab = await VocabularyRepository(session).get_many(
        [e.vocabulary_id for e in events if e.vocabulary_id]
        + [t.vocabulary_id for t in tiles.values()],
        include_deleted=True,
    )

    rows: list[dict[str, Any]] = []
    for i, e in enumerate(events):
        board_id, vocabulary_id = e.board_id, e.vocabulary_id
        if e.tile_id is not None:
            tile = tiles.get(e.tile_id)
            if tile is None:
                raise _bad(i, "tile not found")
            if board_id is not None and board_id != tile.board_id:
                raise _bad(i, "tile does not belong to board_id")
            if vocabulary_id is not None and vocabulary_id != tile.vocabulary_id:
                raise _bad(i, "vocabulary_id does not match the tile's vocabulary")
            board_id, vocabulary_id = tile.board_id, tile.vocabulary_id
        if board_id is not None:
            board = boards.get(board_id)
            if board is None:
                raise _bad(i, "board not found")
            if board.child_id != e.child_id:
                raise _bad(i, "board belongs to another child")
        if vocabulary_id is not None:
            v = vocab.get(vocabulary_id)
            if v is None:
                raise _bad(i, "vocabulary item not found")
            try:
                ensure_vocabulary_belongs_to_child(v, e.child_id)
            except UnprocessableError as exc:
                raise _bad(i, exc.message) from exc
        rows.append(
            {
                "id": uuid.uuid4(),
                "child_id": e.child_id,
                "client_event_id": e.client_event_id,
                "event_type": e.event_type,
                "occurred_at": e.occurred_at,
                "board_id": board_id,
                "tile_id": e.tile_id,
                "vocabulary_id": vocabulary_id,
                "device_id": e.device_id,
                "recorded_by_user_id": user.id,
                "payload": e.payload,
            }
        )

    repo = EventRepository(session)
    inserted = await repo.insert_ignoring_duplicates(rows)
    keys: list[EventKey] = [(r["child_id"], r["client_event_id"]) for r in rows]
    existing = await repo.ids_for_keys({k for k in keys if k not in inserted})
    await session.commit()

    results, claimed = [], set()
    for key in keys:
        is_new = key in inserted and key not in claimed
        claimed.add(key)
        results.append(
            EventResult(
                id=inserted[key] if key in inserted else existing[key],
                client_event_id=key[1],
                duplicate=not is_new,
            )
        )
    return results
