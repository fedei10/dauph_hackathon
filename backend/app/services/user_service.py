from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError
from app.models.child import ChildAccess, ChildProfile
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import ChildAccessSummary, MeRead, UserRead


async def get_or_create_user(session: AsyncSession, claims: dict[str, Any]) -> User:
    """Map verified Clerk claims to the local user row, creating it on first sight.
    Default Clerk session tokens carry only `sub`; email/name are stored if a custom
    session-token template adds them."""
    user, created = await UserRepository(session).get_or_create(
        claims["sub"], email=claims.get("email"), display_name=claims.get("name")
    )
    if user.deleted_at is not None:
        raise ForbiddenError("This account is disabled")
    if created:
        await session.commit()
    return user


async def get_me(session: AsyncSession, user: User) -> MeRead:
    rows = await session.execute(
        select(ChildProfile.id, ChildProfile.display_name, ChildAccess.role)
        .join(ChildAccess, ChildAccess.child_id == ChildProfile.id)
        .where(
            ChildAccess.user_id == user.id,
            ChildAccess.deleted_at.is_(None),
            ChildProfile.deleted_at.is_(None),
        )
        .order_by(ChildProfile.created_at)
    )
    return MeRead(
        user=UserRead.model_validate(user),
        children=[
            ChildAccessSummary(child_id=cid, display_name=name, role=role) for cid, name, role in rows
        ],
    )
