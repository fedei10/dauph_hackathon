from sqlalchemy import case, or_

from app.models.pictogram import Pictogram
from app.repositories.base_repository import BaseRepository
from app.schemas.common import PageParams


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class PictogramRepository(BaseRepository[Pictogram]):
    model = Pictogram

    async def search(
        self, q: str, params: PageParams, *, language: str | None = None
    ) -> tuple[list[Pictogram], int]:
        # ponytail: ILIKE + keyword match, fine for a small local catalog. Switch to pg_trgm or
        # full-text search when the catalog grows to thousands of symbols.
        term = q.strip().lower()
        pattern = f"%{_like_escape(term)}%"
        filters = [
            Pictogram.child_id.is_(None),
            Pictogram.review_status == "catalog",
            Pictogram.source != "kelma-generated",
            Pictogram.manifest["generated"].astext.is_distinct_from("true"),
            or_(
                Pictogram.label.ilike(pattern, escape="\\"),
                Pictogram.slug.ilike(pattern, escape="\\"),
                *(
                    Pictogram.manifest[k].astext.ilike(pattern, escape="\\")
                    for k in ("label_derja", "label_ar", "label_fr", "label_en", "category")
                ),
                Pictogram.keywords.contains([term]),  # keywords @> ARRAY[term], uses the GIN index
            )
        ]
        if language:
            filters.append(Pictogram.language == language)
        exact_first = case((Pictogram.label.ilike(_like_escape(term), escape="\\"), 0), else_=1)
        return await self.get_all(
            params, *filters, order_by=[exact_first, Pictogram.label, Pictogram.id]
        )
