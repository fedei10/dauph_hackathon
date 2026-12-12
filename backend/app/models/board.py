import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import (
    Base,
    DefaultFlagsMixin,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

if TYPE_CHECKING:
    from app.models.child import ChildProfile
    from app.models.vocabulary import Vocabulary


class CommunicationBoard(
    UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, DefaultFlagsMixin, Base
):
    __tablename__ = "communication_boards"
    __table_args__ = (
        CheckConstraint("grid_rows BETWEEN 1 AND 12", name="grid_rows_range"),
        CheckConstraint("grid_cols BETWEEN 1 AND 12", name="grid_cols_range"),
        # At most one live default board per child.
        Index(
            "uq_communication_boards_default_per_child",
            "child_id",
            unique=True,
            postgresql_where=text("is_default AND deleted_at IS NULL"),
        ),
    )

    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(16), default="aeb", server_default="aeb")
    grid_rows: Mapped[int] = mapped_column(SmallInteger, default=4, server_default="4")
    grid_cols: Mapped[int] = mapped_column(SmallInteger, default=6, server_default="6")
    # Bumped on every tile change so clients can cache snapshots.
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    child: Mapped["ChildProfile"] = relationship(back_populates="boards", lazy="raise")
    tiles: Mapped[list["BoardTile"]] = relationship(
        back_populates="board",
        order_by="BoardTile.position",
        lazy="raise",
        passive_deletes=True,
    )

    @property
    def capacity(self) -> int:
        return self.grid_rows * self.grid_cols


class BoardTile(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """A cell on a board. `position` is assigned once and never changed automatically:
    removing a tile leaves a hole, adding one fills a free slot; nothing is reflowed."""

    __tablename__ = "board_tiles"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_non_negative"),
        Index(
            "uq_board_tiles_live_position",
            "board_id",
            "position",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_board_tiles_live_vocabulary",
            "board_id",
            "vocabulary_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    board_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("communication_boards.id", ondelete="CASCADE"), index=True
    )
    vocabulary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vocabulary.id", ondelete="RESTRICT"), index=True
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    label_override: Mapped[str | None] = mapped_column(String(120))
    background_color: Mapped[str | None] = mapped_column(String(9))
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    board: Mapped[CommunicationBoard] = relationship(back_populates="tiles", lazy="raise")
    vocabulary: Mapped["Vocabulary"] = relationship(lazy="raise")
