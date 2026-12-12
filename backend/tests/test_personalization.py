import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, update

from app.ai_engineering import factory
from app.core.config import settings
from app.main import app
from app.models import BoardTile, ChildAccess, LearningPlan, SocialStory, Vocabulary
from app.services import speech_service
from tests.conftest import STRANGER, auth

API = "/api/v1"
GOAL = "Help Adam ask his teacher for assistance when he doesn't understand an exercise."


class FakeModel:
    bad = 0

    def __init__(self):
        self.tasks = ["story", "exercise"]
        self.words = ["عاوني"]
        self.calls = []

    async def select(self, tools, data):
        return [{"name": "search_pictograms", "args": {"query": "help"}}]

    async def generate(self, schema, instruction, data):
        name = schema.__name__
        self.calls.append(name)
        if name == "Plan":
            return schema(
                objective=GOAL,
                words=self.words,
                tasks=self.tasks,
                decision_summary="Practice asking for help",
            )
        if name == "Words":
            return schema(
                items=[
                    {
                        "label": self.words[-1],
                        "spoken": self.words[-1],
                        "arabic": "مساعدة",
                        "french": "aide",
                        "english": "help",
                        "category": "core",
                        "symbol": self.symbol,
                        "reason": "ask for help",
                    }
                ]
            )
        if name == "Story":
            return schema(
                title="القسم",
                pages=[
                    {"text": "أنا في القسم", "narration": "أنا في القسم", "word": "عاوني"},
                    {"text": "نجم نقول عاوني", "narration": "نجم نقول عاوني", "word": "عاوني"},
                ],
            )
        assert name == "Match"
        self.bad -= 1
        return schema(
            instruction="وين عاوني؟",
            target="عاوني",
            choices=["ماء", "عاوني"],
            correct_choice_index=0 if self.bad >= 0 else 1,
        )


def test_phrases_reuse_tiles_and_keep_real_compounds():
    from app.ai_engineering import resources

    assert resources.resolve_labels(
        ["نحب ماء", "ماء", "بيت الراحة", "عاونّي"], {"نحب", "ماء", "بيت الراحة", "بيت", "الراحة"}
    ) == ["نحب", "ماء", "بيت الراحة", "عاونّي"]


@pytest.fixture(name="model")
def model(tmp_path, monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(factory, "Groq", lambda: fake)
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "ALLOW_DEMO_SYMBOLS", True, raising=False)

    async def synthesize(text, voice=None, **kwargs):
        key = speech_service.cache_key(text, voice)
        speech_service.write(speech_service.path_for(key), b"ID3test")
        return key

    monkeypatch.setattr(speech_service, "synthesize", synthesize)
    return fake


async def plan(client, seeded):
    res = await client.post(
        API + "/agents/plan",
        json={"child_id": str(seeded["child_id"]), "goal": GOAL},
        headers=auth(),
    )
    assert res.status_code == 202, res.text
    return API + "/agents/runs/" + res.json()["data"]["run_id"]


async def poll(client, url):
    for _ in range(250):
        res = await client.get(url, headers=auth())
        assert res.status_code == 200, res.text
        data = res.json()["data"]
        if data["status"] not in ("queued", "running", "publishing"):
            return data
        await asyncio.sleep(0.08)
    pytest.fail("run timed out")


async def decide(client, url, action="approve", v=1, who=None):
    return await client.post(
        url + "/" + action,
        json={"draft_version": v, "feedback": "shorter"},
        headers=auth(who) if who else auth(),
    )


async def resources(client, seeded, kind):
    r = await client.get(f"{API}/children/{seeded['child_id']}/{kind}", headers=auth())
    assert r.status_code == 200
    return r.json()["data"]["items"]


async def test_restart_publish(client, seeded, model, db):
    model.bad = 1
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        result = await poll(client, url)
        assert result["status"] == "awaiting_approval", result
        assert result["plan"]["reused_vocabulary"][0]["label"] == "عاوني"
        assert model.calls == ["Plan", "Story", "Match", "Match"]
        assert not await resources(client, seeded, "stories")
        assert not list(settings.MEDIA_ROOT.rglob("*.mp3"))
        assert await db.scalar(select(func.count()).select_from(SocialStory)) == 1
        assert (await decide(client, url, v=2)).status_code == 409
        assert (await decide(client, url, who=STRANGER)).status_code == 404
    async with app.router.lifespan_context(app):
        responses = await asyncio.gather(decide(client, url), decide(client, url))
        assert sorted(r.status_code for r in responses) == [202, 409]
        data = await poll(client, url)
        assert data["status"] == "completed", data
        assert (await decide(client, url)).status_code == 409
        (story,) = await resources(client, seeded, "stories")
        (exercise,) = await resources(client, seeded, "exercises")
        assert exercise["choices"][exercise["correct_choice_index"]]["label"] == "عاوني"
        audio = API + "/speech/" + story["pages"][0]["audio_id"]
        assert (await client.get(audio, headers=auth())).content == b"ID3test"
        assert (await client.get(audio, headers=auth(STRANGER))).status_code == 404


async def test_revise_reject(client, seeded, model, db):
    model.tasks = ["story"]
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["draft_version"] == 1
        assert (await decide(client, url, "revise")).status_code == 202
        draft = await poll(client, url)
        assert draft["draft_version"] == 2 and not draft["plan"]["exercises"]
        assert (await decide(client, url)).status_code == 409
        assert (await decide(client, url, "reject", 2)).status_code == 202
        assert (await poll(client, url))["status"] == "rejected"
        assert await db.scalar(select(func.count()).select_from(LearningPlan)) == 2
        assert not await resources(client, seeded, "stories")


@pytest.mark.parametrize("symbol", ["help", "unknown"])
async def test_missing_word(client, seeded, model, db, symbol):
    model.words = ["عاوني", "عاونّي"]
    model.symbol = symbol
    model.tasks = ["vocabulary"]
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        data = await poll(client, url)
        assert data["status"] == "awaiting_approval", data
        assert data["plan"]["proposed_vocabulary"][0]["new_board"]
        assert await db.scalar(select(func.count()).select_from(Vocabulary)) == 24
        res = await decide(client, url)
        if symbol == "unknown":
            assert data["plan"]["media_requirements"] and res.status_code == 409
        else:
            assert res.status_code == 202
            assert (await poll(client, url))["status"] == "completed"
            assert await db.scalar(select(func.count()).select_from(Vocabulary)) == 25
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(BoardTile)
                    .where(BoardTile.board_id == seeded["board_id"])
                )
                == 24
            )


async def test_revoke(client, seeded, model, db):
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
        await db.execute(update(ChildAccess).values(deleted_at=datetime.now(UTC)))
        await db.commit()
        assert (await decide(client, url)).status_code == 404
        assert (await client.get(url, headers=auth())).status_code == 404


async def test_bounded_repair(client, seeded, model):
    model.bad = 10
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        result = await poll(client, url)
        assert result["status"] == "failed"
        assert result["issues"][0]["resource"] == "exercise"
        assert result["repair_attempts"] == 2
        assert model.calls.count("Match") == 3
        assert not await resources(client, seeded, "exercises")
