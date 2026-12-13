"""Private, immutable Supabase objects. Only the backend holds the secret."""

import re
from hashlib import sha256

import httpx

from app.core.config import settings

BUCKET = "kelma-pictograms"


def client():
    return httpx.AsyncClient(
        base_url=settings.SUPABASE_URL.rstrip("/") + "/storage/v1/",
        headers={"apikey": settings.SUPABASE_SECRET_KEY},
        timeout=20,
    )


async def ensure_private(http, *, create=False):
    result = await http.get(f"bucket/{BUCKET}")
    if create and result.status_code in (400, 404):
        response = await http.post("bucket", json={"id": BUCKET, "name": BUCKET, "public": False})
        response.raise_for_status()
        result = await http.get(f"bucket/{BUCKET}")
    result.raise_for_status()
    if result.json().get("public") is not False:
        raise ValueError("Private bucket required")


def object_path(key):
    if not re.fullmatch(
        r"(?:catalog|generated)/[a-f0-9-]+/[a-f0-9]{64}[.](png|jpe?g|webp|svg)", key
    ):
        raise ValueError("Invalid pictogram key")
    return f"object/{BUCKET}/{key}"


async def download(http, key, digest):
    response = await http.get(object_path(key))
    response.raise_for_status()
    data = response.content
    if not 0 < len(data) <= 5_000_000 or sha256(data).hexdigest() != digest:
        raise ValueError("Pictogram checksum mismatch")
    return data


async def upload(http, key, data, mime):
    await ensure_private(http)
    response = await http.post(
        object_path(key), content=data, headers={"Content-Type": mime, "x-upsert": "false"}
    )
    # A retry may encounter an object from an interrupted transaction.
    if response.status_code not in (400, 409):
        response.raise_for_status()
    await download(http, key, sha256(data).hexdigest())
