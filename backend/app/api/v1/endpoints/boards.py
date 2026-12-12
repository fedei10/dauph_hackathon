import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.board import BoardRead, BoardSnapshot
from app.schemas.common import ERROR_RESPONSES, ApiResponse, ok
from app.services import board_service

router = APIRouter()

_ERRORS = {k: ERROR_RESPONSES[k] for k in (401, 404, 422)}


@router.get(
    "/{board_id}",
    response_model=ApiResponse[BoardRead],
    responses=_ERRORS,
    summary="Get a board with its tile layout",
    description="Live tiles ordered by `position`. Positions are stable: removing a tile "
    "leaves a gap, nothing is reflowed.",
)
async def get_board(board_id: uuid.UUID, user: CurrentUser, db: DbSession):
    board, tiles = await board_service.get_board(db, user, board_id)
    return ok(board_service.to_board_read(board, tiles))


@router.get(
    "/{board_id}/snapshot",
    response_model=ApiResponse[BoardSnapshot],
    responses=_ERRORS,
    summary="Render-ready board snapshot",
    description="Denormalized payload for AAC devices: every tile with its words, "
    "transliteration and pictogram. Cache it keyed on `version`.",
)
async def get_board_snapshot(board_id: uuid.UUID, user: CurrentUser, db: DbSession):
    board, tiles = await board_service.get_board(db, user, board_id)
    return ok(board_service.to_snapshot(board, tiles))
