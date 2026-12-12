from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models.user import User
from app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_clerk_id(self, clerk_user_id: str, *, include_deleted: bool = False) -> User | None:
        stmt = self._select(deleted=None if include_deleted else False).where(
            User.clerk_user_id == clerk_user_id
        )
        return await self.session.scalar(stmt)

    async def get_or_create(
        self, clerk_user_id: str, *, email: str | None = None, display_name: str | None = None
    ) -> tuple[User, bool]:
        """Race-safe first-login provisioning. Returns (user, created). Includes soft-deleted
        users so a disabled account is detected rather than silently re-created."""
        user = await self.get_by_clerk_id(clerk_user_id, include_deleted=True)
        if user is not None:
            return user, False
        result = await self.session.execute(
            insert(User)
            .values(clerk_user_id=clerk_user_id, email=email, display_name=display_name)
            .on_conflict_do_nothing(index_elements=[User.clerk_user_id])
            .returning(User.id)
        )
        created = result.scalar_one_or_none() is not None
        user = await self.session.scalar(select(User).where(User.clerk_user_id == clerk_user_id))
        assert user is not None
        return user, created
