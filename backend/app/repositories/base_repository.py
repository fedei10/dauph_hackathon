"""Generic repository: the only layer that builds queries. Repositories flush, services commit."""

import uuid
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.base import Base
from app.schemas.common import PageParams

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession):
        self.session = session

    # -- helpers ---------------------------------------------------------------------------
    @property
    def _soft(self) -> bool:
        return hasattr(self.model, "deleted_at")

    def _select(self, *, deleted: bool | None = False) -> Select[tuple[ModelT]]:
        """deleted=False: live rows, True: soft-deleted rows only, None: everything."""
        stmt = select(self.model)
        if self._soft and deleted is not None:
            col = self.model.deleted_at  # type: ignore[attr-defined]
            stmt = stmt.where(col.is_not(None) if deleted else col.is_(None))
        return stmt

    def _default_order(self) -> list[Any]:
        return [self.model.created_at, self.model.id]  # type: ignore[attr-defined]

    async def count(self, stmt: Select[Any]) -> int:
        return (
            await self.session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        ) or 0

    async def _page(self, stmt: Select[tuple[ModelT]], params: PageParams) -> tuple[list[ModelT], int]:
        total = await self.count(stmt)
        rows = await self.session.scalars(stmt.offset(params.offset).limit(params.page_size))
        return list(rows), total

    def _ensure_deletable(self, obj: ModelT) -> None:
        if getattr(obj, "can_delete", True) is False:
            raise ConflictError(f"This {self.model.__name__} is protected and cannot be deleted")

    # -- reads -----------------------------------------------------------------------------
    async def get_all(
        self,
        params: PageParams,
        *filters: ColumnElement[bool],
        order_by: Sequence[Any] | None = None,
    ) -> tuple[list[ModelT], int]:
        stmt = self._select().where(*filters).order_by(*(order_by or self._default_order()))
        return await self._page(stmt, params)

    async def get_all_soft_deleted(
        self, params: PageParams, *filters: ColumnElement[bool]
    ) -> tuple[list[ModelT], int]:
        stmt = self._select(deleted=True).where(*filters).order_by(*self._default_order())
        return await self._page(stmt, params)

    async def get_by_id(self, id_: uuid.UUID, *, include_deleted: bool = False) -> ModelT | None:
        stmt = self._select(deleted=None if include_deleted else False).where(
            self.model.id == id_  # type: ignore[attr-defined]
        )
        return await self.session.scalar(stmt)

    async def get_many(
        self, ids: Iterable[uuid.UUID], *, include_deleted: bool = False
    ) -> dict[uuid.UUID, ModelT]:
        ids = set(ids)
        if not ids:
            return {}
        stmt = self._select(deleted=None if include_deleted else False).where(
            self.model.id.in_(ids)  # type: ignore[attr-defined]
        )
        return {row.id: row for row in await self.session.scalars(stmt)}  # type: ignore[attr-defined]

    # -- writes ----------------------------------------------------------------------------
    async def store(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        await self.session.flush()
        return obj

    async def update(self, obj: ModelT, values: Mapping[str, Any]) -> ModelT:
        for key, value in values.items():
            setattr(obj, key, value)
        await self.session.flush()
        return obj

    async def soft_delete(self, obj: ModelT) -> ModelT:
        self._ensure_deletable(obj)
        obj.deleted_at = datetime.now(UTC)  # type: ignore[attr-defined]
        await self.session.flush()
        return obj

    async def restore(self, obj: ModelT) -> ModelT:
        obj.deleted_at = None  # type: ignore[attr-defined]
        await self.session.flush()
        return obj

    async def hard_delete(self, obj: ModelT) -> None:
        self._ensure_deletable(obj)
        await self.session.delete(obj)
        await self.session.flush()
