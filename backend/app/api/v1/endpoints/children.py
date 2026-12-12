import uuid

from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, DbSession, PageDep
from app.schemas.board import BoardSummary
from app.schemas.child import ChildCreate, ChildRead, ChildUpdate
from app.schemas.common import ERROR_RESPONSES, ApiResponse, Page, ok, paginated
from app.services import board_service, child_service

router = APIRouter()

_AUTH_ERRORS = {k: ERROR_RESPONSES[k] for k in (401, 404, 422)}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ChildRead],
    responses={k: ERROR_RESPONSES[k] for k in (401, 422)},
    summary="Create a child profile",
    description="Creates the profile, makes the caller its **owner**, and creates a default "
    "starter board populated with the shared core vocabulary.",
)
async def create_child(body: ChildCreate, user: CurrentUser, db: DbSession):
    child = await child_service.create_child(db, user, body)
    return ok(child, "Child profile created", status.HTTP_201_CREATED)


@router.get(
    "",
    response_model=ApiResponse[Page[ChildRead]],
    responses={401: ERROR_RESPONSES[401]},
    summary="List children the caller can access",
)
async def list_children(user: CurrentUser, db: DbSession, params: PageDep):
    items, total = await child_service.list_children(db, user, params)
    return ok(paginated(items, total, params))


@router.get(
    "/{child_id}",
    response_model=ApiResponse[ChildRead],
    responses=_AUTH_ERRORS,
    summary="Get a child profile",
)
async def get_child(child_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return ok(await child_service.get_child(db, user, child_id))


@router.patch(
    "/{child_id}",
    response_model=ApiResponse[ChildRead],
    responses={k: ERROR_RESPONSES[k] for k in (401, 403, 404, 422)},
    summary="Update a child profile",
    description="Partial update; only fields present in the body change. "
    "Requires the **owner** or **caregiver** role.",
)
async def update_child(child_id: uuid.UUID, body: ChildUpdate, user: CurrentUser, db: DbSession):
    return ok(await child_service.update_child(db, user, child_id, body), "Child profile updated")


@router.get(
    "/{child_id}/boards",
    response_model=ApiResponse[Page[BoardSummary]],
    responses=_AUTH_ERRORS,
    summary="List a child's communication boards",
    description="Default board first, then by creation date.",
)
async def list_child_boards(child_id: uuid.UUID, user: CurrentUser, db: DbSession, params: PageDep):
    boards, total = await board_service.list_boards(db, user, child_id, params)
    items = [BoardSummary.model_validate(b) for b in boards]
    return ok(paginated(items, total, params))
