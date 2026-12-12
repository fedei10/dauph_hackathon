import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.board import BoardTile, CommunicationBoard
from app.models.vocabulary import Vocabulary
from app.repositories.base_repository import BaseRepository
from app.schemas.common import PageParams


class BoardRepository(BaseRepository[CommunicationBoard]):
    model = CommunicationBoard

    async def list_for_child(
        self, child_id: uuid.UUID, params: PageParams
    ) -> tuple[list[CommunicationBoard], int]:
        return await self.get_all(
            params,
            CommunicationBoard.child_id == child_id,
            order_by=[
                CommunicationBoard.is_default.desc(),
                CommunicationBoard.created_at,
                CommunicationBoard.id,
            ],
        )


class TileRepository(BaseRepository[BoardTile]):
    model = BoardTile

    async def live_tiles(self, board_id: uuid.UUID, *, with_vocabulary: bool = False) -> list[BoardTile]:
        stmt = self._select().where(BoardTile.board_id == board_id).order_by(BoardTile.position)
        if with_vocabulary:
            stmt = stmt.options(selectinload(BoardTile.vocabulary).selectinload(Vocabulary.pictogram))
        return list(await self.session.scalars(stmt))

    async def occupied_positions(self, board_id: uuid.UUID) -> set[int]:
        stmt = select(BoardTile.position).where(
            BoardTile.board_id == board_id, BoardTile.deleted_at.is_(None)
        )
        return set(await self.session.scalars(stmt))
