"""Import a JSON array. --verified attests the operator reviewed provenance and redistribution."""

import argparse
import asyncio
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Pictogram
from app.services.pictogram_service import IMAGE_TYPES


class Symbol(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True, str_min_length=1, str_max_length=120, extra="forbid"
    )
    external_id: str = Field(pattern="^[a-z0-9_-]+$", max_length=80)
    label_derja: str
    label_ar: str
    label_fr: str
    label_en: str
    keywords: list[str]
    category: str
    image_path: str
    creator: str
    license: str | None


async def load(path, verified=False):
    items = TypeAdapter(list[Symbol]).validate_json(path.read_bytes())
    async with SessionLocal.begin() as db:
        for item in items:
            asset = (settings.MEDIA_ROOT / item.image_path).resolve()
            if (
                Path(item.image_path).is_absolute()
                or asset.suffix.lower() not in IMAGE_TYPES
                or ".." in Path(item.image_path).parts
                or not asset.is_relative_to((settings.MEDIA_ROOT / "pictograms").resolve())
                or not asset.is_file()
                or not 0 < asset.stat().st_size <= 5_000_000
            ):
                raise ValueError("Expected local file under media/pictograms")
            if verified and not item.license:
                raise ValueError("Redistribution terms required")
            values = {
                "label": item.label_derja,
                "language": "aeb",
                "keywords": [k.lower() for k in item.keywords],
                "source": "kelma-verified" if verified else "kelma-unverified",
                "license": item.license or "Unverified",
                "image_path": item.image_path if verified else None,
                "manifest": {**item.model_dump(), "sha256": sha256(asset.read_bytes()).hexdigest()},
                "alt_text": item.label_en,
            }
            stmt = insert(Pictogram).values(slug=item.external_id, **values)
            result = await db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["slug"],
                    set_=values,
                    where=Pictogram.source == "kelma-unverified",
                )
            )
            if not result.rowcount:
                print("Protected existing symbol", item.external_id)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--verified", action="store_true")
    args = cli.parse_args()
    asyncio.run(load(args.manifest, args.verified))
