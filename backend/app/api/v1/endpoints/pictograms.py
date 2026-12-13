from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.api.dependencies import CurrentUser, DbSession, PageDep
from app.schemas.common import ERROR_RESPONSES, ApiResponse, Page, ok, paginated
from app.schemas.pictogram import PictogramRead
from app.services import pictogram_service

router = APIRouter()


@router.get(
    "/search",
    response_model=ApiResponse[Page[PictogramRead]],
    responses={k: ERROR_RESPONSES[k] for k in (401, 422)},
    summary="Search the pictogram catalog",
    description="Case-insensitive match on label and slug, or exact keyword match. "
    "Exact label matches come first. Every result carries its `source` and `license`.",
)
async def search_pictograms(
    user: CurrentUser,
    db: DbSession,
    params: PageDep,
    q: Annotated[str, Query(min_length=1, max_length=80, examples=["water"])],
    language: Annotated[str | None, Query(max_length=16, examples=["en"])] = None,
):
    items, total = await pictogram_service.search(db, q, params, language=language)
    return ok(paginated([PictogramRead.model_validate(p) for p in items], total, params))


@router.get(
    "/{pictogram_id}/image", response_class=Response, responses={200: {"content": {"image/*": {}}}}
)
async def image(pictogram_id: UUID, user: CurrentUser, db: DbSession):
    data, mime = await pictogram_service.image(db, pictogram_id, user)
    return Response(
        data,
        media_type=mime,
        headers={
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
