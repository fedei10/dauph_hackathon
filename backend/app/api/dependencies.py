"""Shared FastAPI dependencies: DB session, Clerk-authenticated user, pagination."""

from typing import Annotated, Any

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_session_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PageParams
from app.services import user_service

DbSession = Annotated[AsyncSession, Depends(get_db)]

# Declares the bearer scheme in OpenAPI (the "Authorize" button in /docs). The token itself
# is read and verified by the Clerk SDK in verify_session_token.
_bearer = HTTPBearer(
    auto_error=False,
    description="Clerk session token: `await getToken()` in the Next.js app.",
)


async def get_clerk_claims(
    request: Request,
    _credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, Any]:
    return await verify_session_token(request)


async def get_current_user(
    request: Request, db: DbSession, claims: Annotated[dict[str, Any], Depends(get_clerk_claims)]
) -> User:
    user = await user_service.get_or_create_user(db, claims)
    request.state.user_id = user.id  # internal UUID for the access log, never the Clerk ID/email
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_page_params(
    # OFFSET must fit a signed bigint even at the largest allowed page size.
    page: Annotated[int, Query(ge=1, le=(2**63 - 1) // 100 + 1, description="1-based page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")] = 20,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


PageDep = Annotated[PageParams, Depends(get_page_params)]
