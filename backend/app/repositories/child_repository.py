import uuid

from sqlalchemy import select

from app.models.child import ChildAccess, ChildAccessRole, ChildProfile
from app.repositories.base_repository import BaseRepository
from app.schemas.common import PageParams


class ChildRepository(BaseRepository[ChildProfile]):
    model = ChildProfile

    async def list_for_user(
        self, user_id: uuid.UUID, params: PageParams
    ) -> tuple[list[tuple[ChildProfile, ChildAccessRole]], int]:
        stmt = (
            select(ChildProfile, ChildAccess.role)
            .join(ChildAccess, ChildAccess.child_id == ChildProfile.id)
            .where(
                ChildAccess.user_id == user_id,
                ChildAccess.deleted_at.is_(None),
                ChildProfile.deleted_at.is_(None),
            )
            .order_by(ChildProfile.created_at, ChildProfile.id)
        )
        total = await self.count(stmt)
        rows = await self.session.execute(stmt.offset(params.offset).limit(params.page_size))
        return [(child, role) for child, role in rows.all()], total


class ChildAccessRepository(BaseRepository[ChildAccess]):
    model = ChildAccess

    async def get_live_access(self, child_id: uuid.UUID, user_id: uuid.UUID) -> ChildAccess | None:
        """The user's live grant on a live child, or None."""
        stmt = (
            select(ChildAccess)
            .join(ChildProfile, ChildProfile.id == ChildAccess.child_id)
            .where(
                ChildAccess.child_id == child_id,
                ChildAccess.user_id == user_id,
                ChildAccess.deleted_at.is_(None),
                ChildProfile.deleted_at.is_(None),
            )
        )
        return await self.session.scalar(stmt)
