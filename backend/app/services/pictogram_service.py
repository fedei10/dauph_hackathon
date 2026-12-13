import asyncio
from hashlib import sha256
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.models.pictogram import Pictogram
from app.repositories.pictogram_repository import PictogramRepository
from app.schemas.common import PageParams
from app.schemas.pictogram import PictogramCreate, PictogramRead
from app.services import pictogram_storage as storage
from app.services.authorization import EDIT_ROLES, READ_ROLES, require_child_role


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
    if (
        p["source"] not in ("kelma-verified", "kelma-generated")
        or not p["license"]
        or not p["image_path"]
    ):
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


def usable(p, child, run=None):
    if not p or p.deleted_at or p.review_status == "rejected":
        return False
    manifest = p.manifest or {}
    if p.review_status == "catalog":
        return not p.child_id and not manifest.get("generated") and p.source != "kelma-generated"
    if not child or p.child_id != child or not manifest.get("generated"):
        return False
    return (p.source == "kelma-verified" and p.review_status == "approved") or (
        p.source == "kelma-generated"
        and p.review_status == "pending"
        and run is not None
        and manifest.get("run_id") == str(run)
    )


async def contents(p):
    if not p.object_key:
        return await asyncio.to_thread(verified_image, PictogramRead.model_validate(p).model_dump())
    try:
        async with storage.client() as http:
            data = await storage.download(http, p.object_key, p.manifest["sha256"])
            return data, IMAGE_TYPES[Path(p.object_key).suffix]
    except (httpx.HTTPError, ValueError, KeyError):
        return None


async def image(db, pictogram_id, user):
    p = await PictogramRepository(db).get_by_id(pictogram_id)
    if p and usable(p, p.child_id, (p.manifest or {}).get("run_id")):
        if p.child_id:
            await require_child_role(
                db, user, p.child_id, EDIT_ROLES if p.review_status == "pending" else READ_ROLES
            )
        if result := await contents(p):
            return result
    raise NotFoundError("Verified symbol unavailable")
