import uuid
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, SmallInteger, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum

if TYPE_CHECKING:
    from app.models.board import CommunicationBoard
    from app.models.user import User


class ChildAccessRole(StrEnum):
    OWNER = "owner"
    CAREGIVER = "caregiver"
    THERAPIST = "therapist"
    VIEWER = "viewer"


class ChildProfile(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """A child using Kelma. Keep data minimal: a display name and birth year, no full birthdate."""

    __tablename__ = "child_profiles"

    display_name: Mapped[str] = mapped_column(String(80))
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    # ISO 639-3; "aeb" = Tunisian Arabic (Derja).
    primary_language: Mapped[str] = mapped_column(
        String(16), default="aeb", server_default="aeb"
    )
    communication_level: Mapped[str | None] = mapped_column(String(32))
    preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    accesses: Mapped[list["ChildAccess"]] = relationship(
        back_populates="child", lazy="raise", passive_deletes=True
    )
    boards: Mapped[list["CommunicationBoard"]] = relationship(
        back_populates="child", lazy="raise", passive_deletes=True
    )


class ChildAccess(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Grants one user a role on one child. Revoking = soft delete; re-granting = restore."""

    __tablename__ = "child_access"
    __table_args__ = (UniqueConstraint("child_id", "user_id"),)

    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[ChildAccessRole] = mapped_column(str_enum(ChildAccessRole, "child_access_role"))
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    child: Mapped[ChildProfile] = relationship(back_populates="accesses", lazy="raise")
    user: Mapped["User"] = relationship(
        back_populates="child_accesses", foreign_keys=[user_id], lazy="raise"
    )
