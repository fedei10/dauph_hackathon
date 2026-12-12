from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.common import ERROR_RESPONSES, ApiResponse, ok
from app.schemas.user import MeRead
from app.services import user_service

router = APIRouter()


@router.get(
    "/me",
    response_model=ApiResponse[MeRead],
    responses={401: ERROR_RESPONSES[401]},
    summary="Current user",
    description="Verifies the Clerk session token, provisions the local user on first call, "
    "and returns it with the children the user can access.",
)
async def me(user: CurrentUser, db: DbSession):
    return ok(await user_service.get_me(db, user))
