from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pictogram import Pictogram
from app.repositories.pictogram_repository import PictogramRepository
from app.schemas.common import PageParams
from app.schemas.pictogram import PictogramCreate


async def search(
    session: AsyncSession, q: str, params: PageParams, *, language: str | None = None
) -> tuple[list[Pictogram], int]:
    return await PictogramRepository(session).search(q, params, language=language)


async def create_pictogram(session: AsyncSession, data: PictogramCreate) -> Pictogram:
    pictogram = await PictogramRepository(session).store(Pictogram(**data.model_dump()))
    await session.commit()
    return pictogram
