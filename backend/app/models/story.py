import uuid

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.goal import ReviewStatus


class SocialStory(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "social_stories"

    child_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(16), default="aeb", server_default="aeb")
    status: Mapped[ReviewStatus] = mapped_column(
        str_enum(ReviewStatus, "social_story_status"),
        default=ReviewStatus.DRAFT,
        server_default=ReviewStatus.DRAFT.value,
    )
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    pages: Mapped[list["SocialStoryPage"]] = relationship(
        back_populates="story",
        order_by="SocialStoryPage.page_number",
        lazy="raise",
        passive_deletes=True,
    )


class SocialStoryPage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "social_story_pages"
    __table_args__ = (
        UniqueConstraint("story_id", "page_number"),
        CheckConstraint("page_number >= 1", name="page_number_positive"),
    )

    story_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_stories.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(SmallInteger)
    text: Mapped[str] = mapped_column(Text)
    pictogram_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pictograms.id", ondelete="SET NULL")
    )

    story: Mapped[SocialStory] = relationship(back_populates="pages", lazy="raise")
