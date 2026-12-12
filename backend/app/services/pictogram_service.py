import asyncio
from hashlib import sha256

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.models.pictogram import Pictogram
from app.repositories.pictogram_repository import PictogramRepository
from app.schemas.common import PageParams
from app.schemas.pictogram import PictogramCreate, PictogramRead


async def search(
    session: AsyncSession, q: str, params: PageParams, *, language: str | None = None
) -> tuple[list[Pictogram], int]:
    return await PictogramRepository(session).search(q, params, language=language)


async def create_pictogram(session: AsyncSession, data: PictogramCreate) -> Pictogram:
    pictogram = await PictogramRepository(session).store(Pictogram(**data.model_dump()))
    await session.commit()
    return pictogram


IMAGE_TYPES = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def verified_image(p):
    if p["source"] != "kelma-verified" or not p["license"] or not p["image_path"]:
        return None
    try:
        path = (settings.MEDIA_ROOT / p["image_path"]).resolve()
        mime = IMAGE_TYPES.get(path.suffix.lower())
        if not mime or not path.is_relative_to((settings.MEDIA_ROOT / "pictograms").resolve()):
            return None
        if path.is_file() and 0 < path.stat().st_size <= 5_000_000:
            data = path.read_bytes()
            if sha256(data).hexdigest() == (p.get("manifest") or {}).get("sha256"):
                return data, mime
    except OSError:
        return None


async def image(db, pictogram_id):
    p = await PictogramRepository(db).get_by_id(pictogram_id)
    if p:
        result = await asyncio.to_thread(
            verified_image, PictogramRead.model_validate(p).model_dump()
        )
        if result:
            return result
    raise NotFoundError("Verified symbol unavailable")
