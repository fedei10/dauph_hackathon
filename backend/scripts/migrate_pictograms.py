"""Dry run by default. Upload and verify before committing each object key."""

import argparse
import asyncio
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Pictogram
from app.schemas.pictogram import PictogramRead
from app.services import pictogram_storage as storage
from app.services.pictogram_service import verified_image


async def migrate(apply=False):
    async with SessionLocal() as db:
        ids = list(
            await db.scalars(
                select(Pictogram.id).where(
                    Pictogram.deleted_at.is_(None),
                    Pictogram.image_path.is_not(None),
                    Pictogram.object_key.is_(None),
                    Pictogram.review_status != "rejected",
                )
            )
        )
    async with storage.client() as http:
        if apply:
            await storage.ensure_private(http, create=True)
        count = 0
        for pid in ids:
            async with SessionLocal.begin() as db:
                row = await db.get(Pictogram, pid, with_for_update=True)
                if not row or row.deleted_at or row.object_key or row.review_status == "rejected":
                    continue
                result = verified_image(PictogramRead.model_validate(row).model_dump())
                if not result:
                    print("Skipping invalid local file", pid)
                    continue
                if apply:
                    prefix = "generated" if row.child_id else "catalog"
                    key = f"{prefix}/{pid}/{row.manifest['sha256']}{Path(row.image_path).suffix.lower()}"
                    await storage.upload(http, key, *result)
                    row.object_key = key
                count += 1
    print("Migrated" if apply else "Eligible", count, "of", len(ids))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    asyncio.run(migrate(parser.parse_args().apply))
