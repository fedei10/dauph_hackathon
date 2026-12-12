import uuid
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert

from app.models.event import CommunicationEvent
from app.repositories.base_repository import BaseRepository

EventKey = tuple[uuid.UUID, str]  # (child_id, client_event_id)


class EventRepository(BaseRepository[CommunicationEvent]):
    model = CommunicationEvent

    async def insert_ignoring_duplicates(self, rows: list[dict[str, Any]]) -> dict[EventKey, uuid.UUID]:
        """Multi-row INSERT ... ON CONFLICT DO NOTHING. Returns ids of the rows actually inserted;
        rows whose (child_id, client_event_id) already exists, in the DB or earlier in the same
        batch, are skipped by Postgres."""
        if not rows:
            return {}
        stmt = (
            insert(CommunicationEvent)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["child_id", "client_event_id"])
            .returning(
                CommunicationEvent.id,
                CommunicationEvent.child_id,
                CommunicationEvent.client_event_id,
            )
        )
        result = await self.session.execute(stmt)
        return {(r.child_id, r.client_event_id): r.id for r in result}

    async def ids_for_keys(self, keys: set[EventKey]) -> dict[EventKey, uuid.UUID]:
        if not keys:
            return {}
        stmt = select(
            CommunicationEvent.id, CommunicationEvent.child_id, CommunicationEvent.client_event_id
        ).where(
            tuple_(CommunicationEvent.child_id, CommunicationEvent.client_event_id).in_(list(keys))
        )
        result = await self.session.execute(stmt)
        return {(r.child_id, r.client_event_id): r.id for r in result}
