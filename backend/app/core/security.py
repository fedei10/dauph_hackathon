"""Clerk session-token verification. Clerk is the identity provider; this module only asks
Clerk's official SDK whether the bearer token is a valid session token for this app."""

from typing import Any

from clerk_backend_api.security import authenticate_request_async
from clerk_backend_api.security.types import AuthenticateRequestOptions, Requestish

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


def _options() -> AuthenticateRequestOptions:
    return AuthenticateRequestOptions(
        secret_key=settings.CLERK_SECRET_KEY.get_secret_value(),
        jwt_key=settings.CLERK_JWT_KEY.get_secret_value() if settings.CLERK_JWT_KEY else None,
        authorized_parties=settings.CLERK_AUTHORIZED_PARTIES or None,
        accepts_token=["session_token"],
    )


async def verify_session_token(request: Requestish) -> dict[str, Any]:
    """Return the verified token claims (`sub` = Clerk user id) or raise 401.

    Reads `Authorization: Bearer <token>` or the `__session` cookie. Verification is
    networkless when CLERK_JWT_KEY is set; otherwise the SDK fetches Clerk's JWKS."""
    state = await authenticate_request_async(request, _options())
    if not state.is_signed_in or not state.payload or not state.payload.get("sub"):
        raise UnauthorizedError(state.message or "Not authenticated")
    return state.payload
