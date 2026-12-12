import uuid

from sqlalchemy import or_

from app.models.vocabulary import Vocabulary
from app.repositories.base_repository import BaseRepository
from app.schemas.common import PageParams


class VocabularyRepository(BaseRepository[Vocabulary]):
    model = Vocabulary

    async def shared_defaults(self) -> list[Vocabulary]:
        """Shared default vocabulary in its intended board order (used for starter boards)."""
        stmt = (
            self._select()
            .where(Vocabulary.child_id.is_(None), Vocabulary.is_default.is_(True))
            .order_by(Vocabulary.sort_order, Vocabulary.text)
        )
        return list(await self.session.scalars(stmt))

    async def available_for_child(
        self, child_id: uuid.UUID, params: PageParams
    ) -> tuple[list[Vocabulary], int]:
        return await self.get_all(
            params,
            or_(Vocabulary.child_id.is_(None), Vocabulary.child_id == child_id),
            order_by=[Vocabulary.sort_order, Vocabulary.text, Vocabulary.id],
        )
