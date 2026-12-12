"""Communication boards and tiles.

Stable positions: a tile's `position` is set once, when it is created, and no code path ever
changes it. Removing a tile leaves its slot empty; adding a tile takes the first free slot (or
an explicit free one). Nothing is compacted, sorted or reflowed, so a child's motor memory
of where words live on the board is never broken behind their back."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.models.board import BoardTile, CommunicationBoard
from app.models.child import ChildProfile
from app.models.user import User
from app.repositories.board_repository import BoardRepository, TileRepository
from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.board import (
    BoardRead,
    BoardSnapshot,
    BoardSummary,
    SnapshotPictogram,
    SnapshotTile,
    TileRead,
)
from app.schemas.common import PageParams
from app.services.pictogram_service import usable
from app.services.authorization import require_child_role
from app.services.vocabulary_service import get_usable_for_child

DEFAULT_GRID_ROWS = 4
DEFAULT_GRID_COLS = 6

_UNSET = object()


# -- reads (authorized) --------------------------------------------------------------------
async def list_boards(
    session: AsyncSession, user: User, child_id: uuid.UUID, params: PageParams
) -> tuple[list[CommunicationBoard], int]:
    await require_child_role(session, user, child_id)
    return await BoardRepository(session).list_for_child(child_id, params)


async def get_board(
    session: AsyncSession, user: User, board_id: uuid.UUID
) -> tuple[CommunicationBoard, list[BoardTile]]:
    board = await BoardRepository(session).get_by_id(board_id)
    if board is None:
        raise NotFoundError("Board not found")
    await require_child_role(session, user, board.child_id, not_found_message="Board not found")
    tiles = await TileRepository(session).live_tiles(board.id, with_vocabulary=True)
    return board, tiles


def to_board_read(board: CommunicationBoard, tiles: list[BoardTile]) -> BoardRead:
    return BoardRead(
        **BoardSummary.model_validate(board).model_dump(),
        tiles=[
            TileRead(
                id=t.id,
                position=t.position,
                row=t.position // board.grid_cols,
                col=t.position % board.grid_cols,
                vocabulary_id=t.vocabulary_id,
                label_override=t.label_override,
                background_color=t.background_color,
                is_hidden=t.is_hidden,
            )
            for t in tiles
        ],
    )


def to_snapshot(board: CommunicationBoard, tiles: list[BoardTile]) -> BoardSnapshot:
    snapshot_tiles = []
    for t in tiles:
        v = t.vocabulary
        p = v.pictogram
        snapshot_tiles.append(
            SnapshotTile(
                tile_id=t.id,
                position=t.position,
                row=t.position // board.grid_cols,
                col=t.position % board.grid_cols,
                label=t.label_override or v.text,
                vocabulary_id=v.id,
                text=v.text,
                transliteration=v.transliteration,
                gloss_en=v.gloss_en,
                category=v.category,
                background_color=t.background_color,
                is_hidden=t.is_hidden,
                pictogram=SnapshotPictogram.model_validate(p, from_attributes=True)
                if usable(p,board.child_id)
                else None,
            )
        )
    return BoardSnapshot(
        board_id=board.id,
        child_id=board.child_id,
        name=board.name,
        language=board.language,
        grid_rows=board.grid_rows,
        grid_cols=board.grid_cols,
        version=board.version,
        generated_at=datetime.now(UTC),
        tiles=snapshot_tiles,
    )


# -- writes --------------------------------------------------------------------------------
# Authorization for these is the caller's job (no tile-editing endpoints are exposed yet).
async def create_board(
    session: AsyncSession,
    child_id: uuid.UUID,
    *,
    name: str,
    description: str | None = None,
    language: str = "aeb",
    grid_rows: int = DEFAULT_GRID_ROWS,
    grid_cols: int = DEFAULT_GRID_COLS,
    is_default: bool = False,
    can_delete: bool = True,
) -> CommunicationBoard:
    return await BoardRepository(session).store(
        CommunicationBoard(
            child_id=child_id,
            name=name,
            description=description,
            language=language,
            grid_rows=grid_rows,
            grid_cols=grid_cols,
            is_default=is_default,
            can_delete=can_delete,
        )
    )


async def create_default_board(session: AsyncSession, child: ChildProfile) -> CommunicationBoard:
    """Starter board filled with the shared default vocabulary, in its defined order.
    Positions are assigned here once, at creation. Does not commit."""
    board = await create_board(
        session,
        child.id,
        name=f"{child.display_name} — starter board",
        description="Core vocabulary to start with",
        language=child.primary_language,
        is_default=True,
        can_delete=False,
    )
    vocab = await VocabularyRepository(session).shared_defaults()
    tiles = TileRepository(session)
    for position, v in enumerate(vocab[: board.capacity]):
        await tiles.store(BoardTile(board_id=board.id, vocabulary_id=v.id, position=position))
    return board


async def add_tile(
    session: AsyncSession,
    board: CommunicationBoard,
    vocabulary_id: uuid.UUID,
    *,
    position: int | None = None,
    label_override: str | None = None,
    background_color: str | None = None,
) -> BoardTile:
    """Put a word in a free slot. Never moves an existing tile to make room."""
    await get_usable_for_child(session, vocabulary_id, board.child_id)
    tiles = TileRepository(session)
    occupied = await tiles.occupied_positions(board.id)
    if position is None:
        position = next((p for p in range(board.capacity) if p not in occupied), None)
        if position is None:
            raise ConflictError("Board is full; remove a tile or enlarge the grid first")
    elif not 0 <= position < board.capacity:
        raise UnprocessableError(f"Position must be between 0 and {board.capacity - 1}")
    elif position in occupied:
        raise ConflictError(
            f"Position {position} is already taken; existing tiles are never moved automatically"
        )
    tile = await tiles.store(
        BoardTile(
            board_id=board.id,
            vocabulary_id=vocabulary_id,
            position=position,
            label_override=label_override,
            background_color=background_color,
        )
    )
    board.version += 1
    await session.commit()
    return tile


async def remove_tile(session: AsyncSession, board: CommunicationBoard, tile_id: uuid.UUID) -> None:
    """Soft-delete one tile. Its slot stays empty; no other tile moves."""
    tiles = TileRepository(session)
    tile = await tiles.get_by_id(tile_id)
    if tile is None or tile.board_id != board.id:
        raise NotFoundError("Tile not found on this board")
    await tiles.soft_delete(tile)
    board.version += 1
    await session.commit()


async def update_tile(
    session: AsyncSession,
    board: CommunicationBoard,
    tile_id: uuid.UUID,
    *,
    label_override: str | None | object = _UNSET,
    background_color: str | None | object = _UNSET,
    is_hidden: bool | object = _UNSET,
) -> BoardTile:
    """Change how a tile looks. Position is deliberately not editable here."""
    tiles = TileRepository(session)
    tile = await tiles.get_by_id(tile_id)
    if tile is None or tile.board_id != board.id:
        raise NotFoundError("Tile not found on this board")
    values = {
        k: v
        for k, v in {
            "label_override": label_override,
            "background_color": background_color,
            "is_hidden": is_hidden,
        }.items()
        if v is not _UNSET
    }
    await tiles.update(tile, values)
    board.version += 1
    await session.commit()
    return tile
