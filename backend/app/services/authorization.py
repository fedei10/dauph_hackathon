"""Child-level authorization. Every read or write of child data goes through require_child_role."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.child import ChildAccess, ChildAccessRole
from app.models.user import User
from app.repositories.child_repository import ChildAccessRepository

READ_ROLES = frozenset(ChildAccessRole)
EDIT_ROLES = frozenset({ChildAccessRole.OWNER, ChildAccessRole.CAREGIVER})
RECORD_EVENT_ROLES = frozenset(
    {ChildAccessRole.OWNER, ChildAccessRole.CAREGIVER, ChildAccessRole.THERAPIST}
)


async def require_child_role(
    session: AsyncSession,
    user: User,
    child_id: uuid.UUID,
    allowed: frozenset[ChildAccessRole] = READ_ROLES,
    *,
    not_found_message: str = "Child not found",
) -> ChildAccess:
    """No grant (or deleted child) -> 404, so callers cannot probe which child ids exist.
    A grant whose role is not allowed -> 403."""
    access = await ChildAccessRepository(session).get_live_access(child_id, user.id)
    if access is None:
        raise NotFoundError(not_found_message)
    if access.role not in allowed:
        raise ForbiddenError(f"Your role '{access.role.value}' does not allow this action")
    return access
