"""On-demand pictograms: validation, bounded generation, failure isolation, reuse. Synthetic data."""

import io

import pytest
from PIL import Image

from app.ai_engineering import factory, pictures
from app.ai_engineering.context import Scope
from app.core.config import settings
from app.services.pictogram_service import verified_image
from scripts.seed import seed_id
from tests.conftest import CAREGIVER


def png(size=256):
    out = io.BytesIO()
    Image.new("RGB", (size, size), "red").save(out, "PNG")
    return out.getvalue()


def test_clean_rejects_non_images():
    with pytest.raises(Image.UnidentifiedImageError):
        pictures.clean(b"<svg onload=alert(1)/>")
    with pytest.raises(ValueError):
        pictures.clean(png(32))
    assert pictures.clean(png()).startswith(b"\x89PNG")


async def test_fill_generates_limits_survives_failures_and_reuses(monkeypatch, tmp_path, seeded):
    scope = Scope(seeded["child_id"], seed_id(f"user:{CAREGIVER}"))
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", True)
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "IMAGE_LIMIT", 2)
    sent, events = [], []

    async def draw(prompt):
        sent.append(prompt)
        if "broken" in prompt:
            raise RuntimeError("provider down")
        return png(), "cloudflare", settings.IMAGE_MODEL

    async def describe(llm, words):
        return {label: f"a {gloss}" for label, gloss in words.items()}

    monkeypatch.setattr(pictures, "draw", draw)
    monkeypatch.setattr(pictures, "describe", describe)
    monkeypatch.setattr(factory, "record", lambda e, key="routing": events.append(e))
    s = {
        "context": {"get_existing_vocabulary": [{"label": "ماء", "english": "water"}]},
        "words": [
            {"label": "تفاح", "english": "broken apple"},
            {"label": "كرة", "english": "ball"},
        ],
    }

    found = await pictures.fill(None, "run-1", s, ["ماء", "تفاح", "كرة"], scope=scope)

    # One generated, one provider failure kept as unresolved, one over the per-run limit.
    assert set(found) == {"ماء"}
    assert [e["outcome"] for e in events[0]["images"]] == ["limit", "generated", "failed"]
    assert all(p.startswith(pictures.STYLE) for p in sent)  # fixed style + description only
    water = found["ماء"]
    assert water["source"] == pictures.DRAFT
    assert verified_image(water)  # stored, hash-checked, viewable for caregiver review

    # A retry of the same draft reuses it instead of generating again.
    sent.clear()
    again = await pictures.fill(None, "run-1", s, ["ماء"], scope=scope)
    assert again["ماء"]["id"] == water["id"] and not sent


def test_production_is_strict_even_with_demo_flag(monkeypatch):
    from app.ai_engineering.resources import ready

    monkeypatch.setattr(settings, "ALLOW_DEMO_SYMBOLS", True)
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert not ready({"source": "kelma-placeholder", "glyph": "x"})


async def test_duplicate_and_failed_persistence(seeded, monkeypatch, tmp_path, db):
    import asyncio

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.models import Pictogram
    from app.services import pictogram_storage as storage

    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "PICTOGRAM_STORAGE", "supabase")
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", True)
    draws, keys = [], []

    async def draw(prompt):
        draws.append(prompt)
        return png(), "cloudflare", settings.IMAGE_MODEL

    async def upload(http, key, data, mime):
        keys.append(key)
        if len(keys) == 1:
            raise TimeoutError()

    flush = AsyncSession.flush

    async def fail_once(self, *args, **kwargs):
        await flush(self, *args, **kwargs)
        if len(keys) == 2:
            raise RuntimeError("rollback after upload")

    monkeypatch.setattr(pictures, "draw", draw)
    monkeypatch.setattr(storage, "upload", upload)
    monkeypatch.setattr(AsyncSession, "flush", fail_once)
    scope = Scope(seeded["child_id"], seed_id(f"user:{CAREGIVER}"))

    async def request():
        return await pictures.fill(
            None, "retry", {"context": {"get_existing_vocabulary": []}}, ["تفاح"], scope=scope
        )

    assert await request() == {}
    assert await request() == {}
    assert not await db.scalar(select(Pictogram).where(Pictogram.child_id == scope.child))
    a, b = await asyncio.gather(request(), request())
    assert a["تفاح"]["id"] == b["تفاح"]["id"]
    assert len(draws) == 1 and len(keys) == 3 and len(set(keys)) == 1
    assert (
        len((await db.scalars(select(Pictogram).where(Pictogram.child_id == scope.child))).all())
        == 1
    )


async def test_private_draft_and_rejection(client, seeded, monkeypatch, tmp_path, db):
    from uuid import uuid4

    from sqlalchemy import select

    from app.ai_engineering import factory
    from app.main import app
    from app.models import Pictogram
    from tests.conftest import STRANGER, auth
    from tests.test_personalization import FakeModel, decide, plan, poll

    model = FakeModel()
    model.tasks = ["vocabulary"]
    model.words = ["عاونّي"]
    model.symbol = "not-found"
    monkeypatch.setattr(factory, "create", lambda: model)
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", True)
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)

    async def draw(prompt):
        return png(), "cloudflare", settings.IMAGE_MODEL

    monkeypatch.setattr(pictures, "draw", draw)
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        draft = await poll(client, url)
        pid = draft["plan"]["proposed_vocabulary"][0]["pictogram_id"]
        image = f"/api/v1/pictograms/{pid}/image"
        assert (await client.get(image, headers=auth())).status_code == 200
        assert (await client.get(image, headers=auth(STRANGER))).status_code == 404
        assert not (
            await client.get("/api/v1/pictograms/search", params={"q": "عاونّي"}, headers=auth())
        ).json()["data"]["items"]
        assert not await db.scalar(pictures.generated("عاونّي", uuid4(), draft["run_id"]))
        assert not await db.scalar(pictures.generated("عاونّي", seeded["child_id"], uuid4()))
        assert (await decide(client, url, "reject")).status_code == 202
        assert (await poll(client, url))["status"] == "rejected"
        assert (await client.get(image, headers=auth())).status_code == 404
        assert not await db.scalar(pictures.generated("عاونّي", seeded["child_id"], draft["run_id"]))
        assert (
            await db.scalar(
                select(Pictogram.review_status).where(Pictogram.child_id == seeded["child_id"])
            )
            == "rejected"
        )


async def test_complete_only_missing_and_reuse(client, seeded, monkeypatch, tmp_path, db):
    from uuid import UUID

    from app.main import app
    from app.models import Vocabulary
    from app.services import speech_service
    from tests.pictogram_demo import WORDS, Shapes, speech
    from tests.test_personalization import decide, plan, poll, resources

    model = Shapes()
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", True)
    monkeypatch.setattr(pictures, "draw", model.draw)
    monkeypatch.setattr(factory, "create", lambda: model)
    monkeypatch.setattr(speech_service, "synthesize", speech)
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        first = await poll(client, url)
        assert first["plan"]["media_requirements"] == WORDS[-1:], first
        assert (await decide(client, url)).status_code == 409
        assert (await decide(client, url, "complete-media")).status_code == 202
        second = await poll(client, url)
        assert second["status"] == "awaiting_approval", second
        assert second["draft_id"] == first["draft_id"] and second["draft_version"] == 2
        assert second["plan"]["proposed_vocabulary"][:4] == first["plan"]["proposed_vocabulary"][:4]
        assert not second["plan"]["media_requirements"] and len(model.draws) == 5
        assert model.calls.count("Plan") == model.calls.count("Words") == 1
        assert (await decide(client, url)).status_code == 409
        assert (await decide(client, url, v=2)).status_code == 202
        final = await poll(client, url)
        assert final["status"] == "completed", final
        w = final["plan"]["proposed_vocabulary"][-1]
        word = await db.get(Vocabulary, UUID(w["id"]))
        assert (word.gloss_en, word.gloss_fr, word.gloss_ar) == ("heart", "coeur", "قلب")
        assert (await resources(client, seeded, "stories"))[0]["pages"][-1]["pictogram_id"] == w[
            "pictogram_id"
        ]
        assert (await resources(client, seeded, "exercises"))[0]["choices"][-1][
            "pictogram_id"
        ] == w["pictogram_id"]
        again = await poll(client, await plan(client, seeded))
        assert again["plan"]["reused_vocabulary"][-1]["pictogram_id"] == w["pictogram_id"]
        assert len(model.draws) == 5


async def test_duplicate_plan_requests(client, seeded):
    import asyncio
    from uuid import uuid4

    from tests.conftest import auth

    body = {
        "child_id": str(seeded["child_id"]),
        "goal": "نتعلّم الأشكال",
        "request_id": str(uuid4()),
    }

    async def send():
        return await client.post("/api/v1/agents/plan", json=body, headers=auth())

    a, b = await asyncio.gather(send(), send())
    assert a.status_code == b.status_code == 202
    assert a.json()["data"]["run_id"] == b.json()["data"]["run_id"]
    body["goal"] = "another objective"
    assert (await send()).status_code == 409


async def test_storage_refuses_public_bucket_and_conflicting_bytes():
    from hashlib import sha256

    import httpx

    from app.services import pictogram_storage as storage

    private = False
    data = png()
    key = "generated/123/" + sha256(data).hexdigest() + ".png"

    async def respond(request):
        if "/bucket/" in request.url.path:
            return httpx.Response(200, json={"public": not private})
        if request.method == "POST":
            assert request.headers["x-upsert"] == "false"
            return httpx.Response(409)
        return httpx.Response(200, content=data)

    async with httpx.AsyncClient(
        base_url="https://example.invalid", transport=httpx.MockTransport(respond)
    ) as http:
        with pytest.raises(ValueError, match="Private"):
            await storage.upload(http, key, data, "image/png")
        private = True
        await storage.upload(http, key, data, "image/png")
        with pytest.raises(ValueError, match="checksum"):
            await storage.upload(http, key, png(180), "image/png")
