import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnprocessableError
from app.models.child import ChildAccess, ChildAccessRole, ChildProfile
from app.models.user import User
from app.repositories.child_repository import ChildAccessRepository, ChildRepository
from app.schemas.child import ChildCreate, ChildRead, ChildUpdate
from app.schemas.common import PageParams
from app.services import board_service
from app.services.authorization import EDIT_ROLES, require_child_role

_NOT_NULLABLE = {"display_name", "primary_language", "preferences"}


def to_child_read(child: ChildProfile, role: ChildAccessRole) -> ChildRead:
    fields = {name: getattr(child, name) for name in ChildRead.model_fields if name != "role"}
    return ChildRead(**fields, role=role)


async def create_child(session: AsyncSession, user: User, data: ChildCreate) -> ChildRead:
    """Creates the profile, makes the caller its owner and gives it a populated starter
    board, all in one transaction."""
    child = await ChildRepository(session).store(
        ChildProfile(**data.model_dump(), created_by_user_id=user.id)
    )
    await ChildAccessRepository(session).store(
        ChildAccess(
            child_id=child.id,
            user_id=user.id,
            role=ChildAccessRole.OWNER,
            granted_by_user_id=user.id,
        )
    )
    await board_service.create_default_board(session, child)
    await session.commit()
    return to_child_read(child, ChildAccessRole.OWNER)


async def list_children(
    session: AsyncSession, user: User, params: PageParams
) -> tuple[list[ChildRead], int]:
    rows, total = await ChildRepository(session).list_for_user(user.id, params)
    return [to_child_read(child, role) for child, role in rows], total


async def get_child(session: AsyncSession, user: User, child_id: uuid.UUID) -> ChildRead:
    access = await require_child_role(session, user, child_id)
    child = await ChildRepository(session).get_by_id(child_id)
    assert child is not None  # live access implies a live child
    return to_child_read(child, access.role)


async def update_child(
    session: AsyncSession, user: User, child_id: uuid.UUID, data: ChildUpdate
) -> ChildRead:
    access = await require_child_role(session, user, child_id, EDIT_ROLES)
    values = data.model_dump(exclude_unset=True)
    if nulls := sorted(k for k in _NOT_NULLABLE if k in values and values[k] is None):
        raise UnprocessableError(f"These fields cannot be null: {', '.join(nulls)}")
    repo = ChildRepository(session)
    child = await repo.get_by_id(child_id)
    assert child is not None
    if values:
        await repo.update(child, values)
        await session.commit()
    return to_child_read(child, access.role)
