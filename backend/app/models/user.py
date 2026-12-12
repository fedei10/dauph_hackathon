from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.child import ChildAccess


class User(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Local mirror of a Clerk user. Clerk owns identity; no credentials are stored here."""

    __tablename__ = "users"

    clerk_user_id: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str | None] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(120))

    child_accesses: Mapped[list["ChildAccess"]] = relationship(
        back_populates="user",
        foreign_keys="ChildAccess.user_id",
        lazy="raise",
        passive_deletes=True,
    )
