import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class AudioAsset(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audio_assets"
    __table_args__ = (UniqueConstraint("child_id", "cache_key"),)
    child_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"))
    cache_key: Mapped[str] = mapped_column(String(64))
