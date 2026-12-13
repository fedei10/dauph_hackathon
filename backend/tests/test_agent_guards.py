import asyncio
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.ai_engineering.context import Scope
from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.main import app
from app.models import ChildAccess, User
from app.services import speech_service
from tests.conftest import CAREGIVER, STRANGER, auth
from tests.test_personalization import API, decide, plan, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401


async def test_scope_tools(db, seeded, model):
    actor = await db.scalar(select(User.id).where(User.clerk_user_id == CAREGIVER))
    scope = Scope(seeded["child_id"], actor)
    tools = scope.tools()
    symbol = (await tools["search_pictograms"].ainvoke({"query": "water"}))["data"][0]
    for name, tool in tools.items():
        args = (
            {"query": "water"}
            if name.startswith("search_")
            else {"pictogram_id": symbol["id"]}
            if name == "get_pictogram"
            else {}
        )
        output = (await tool.ainvoke(args))["data"]
        if name in ("get_active_goals", "get_exercise_history"):
            assert output == []
        elif name == "get_speech_practice_summary":
            assert output["words"] == [] and output["coach_agreement"]["reviewed"] == 0
        elif name == "get_board_capacity":
            assert output["free"] == []
        else:
            assert output
        spoof = {**args, "child_id": str(uuid4())}
        with pytest.raises(ValidationError):
            tool.args_schema.model_validate(spoof)
        if not args:
            assert (await tool.ainvoke(spoof))["data"] == output
    audio = scope.tools(audio=True)
    args = {"text": "ماء"}
    assert not (await audio["get_cached_audio"].ainvoke(args))["key"]
    key = (await audio["generate_speech_audio"].ainvoke(args))["key"]
    assert key and (await audio["get_cached_audio"].ainvoke(args))["key"] == key
    with pytest.raises(NotFoundError):
        await Scope(uuid4(), actor).tools()["get_child_profile"].ainvoke({})


async def test_speak_without_graph(client, seeded, model):
    data = {"child_id": str(seeded["child_id"]), "text": "أنا نحب ماء"}
    assert (
        await client.post(API + "/speech/generate", headers=auth(STRANGER), json=data)
    ).status_code == 404
    res = await client.post(API + "/speech/generate", headers=auth(), json=data)
    audio = res.json()["data"]["audio_id"]
    assert (await client.get(API + "/speech/" + audio, headers=auth())).content == b"ID3test"
    assert (await client.get(API + "/speech/voices", headers=auth())).json()["data"][
        0
    ] == "ar-TN-ReemNeural"
    assert not model.calls


@pytest.mark.parametrize("failure", ["tts", "revoke", "placeholder"])
async def test_protect_publication(client, seeded, model, monkeypatch, db, failure):
    from sqlalchemy import delete

    original = speech_service.synthesize

    async def block(*a, **kw):
        if failure == "tts":
            raise speech_service.SpeechError()
        from app.db.session import SessionLocal

        async with SessionLocal.begin() as revoker:
            await revoker.execute(delete(ChildAccess))
        return await original(*a, **kw)

    monkeypatch.setattr(speech_service, "synthesize", block)
    monkeypatch.setattr(settings, "ALLOW_DEMO_SYMBOLS", failure != "placeholder")
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        draft = await poll(client, url)
        assert draft["status"] == "awaiting_approval"
        res = await decide(client, url)
        if failure == "placeholder":
            assert res.status_code == 409 and draft["plan"]["media_requirements"]
        elif failure == "tts":
            assert (await poll(client, url))["status"] == "failed"
            assert not await resources(client, seeded, "stories")
        else:
            from app.models import AgentRun, LearningPlan, ReviewStatus

            for _ in range(150):
                if await db.scalar(select(AgentRun.status)) == "failed":
                    break
                await asyncio.sleep(0.05)
            assert await db.scalar(select(AgentRun.status)) == "failed"
            assert await db.scalar(select(LearningPlan.status)) != ReviewStatus.APPROVED


async def test_hide_archived_resources(client, seeded, model, db):
    from sqlalchemy import update

    from app.models import Exercise, ExerciseStatus, ReviewStatus, SocialStory

    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
    await db.execute(update(Exercise).values(status=ExerciseStatus.ARCHIVED))
    await db.execute(update(SocialStory).values(status=ReviewStatus.ARCHIVED))
    await db.commit()
    assert not await resources(client, seeded, "stories")
    assert not await resources(client, seeded, "exercises")


async def test_viewer_cannot_review(client, seeded, model, db):
    from app.models import ChildAccessRole, User

    await client.get(API + "/auth/me", headers=auth(STRANGER))
    uid = await db.scalar(select(User.id).where(User.clerk_user_id == STRANGER))
    db.add(ChildAccess(user_id=uid, child_id=seeded["child_id"], role=ChildAccessRole.VIEWER))
    await db.commit()
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
        assert (await client.get(url, headers=auth(STRANGER))).status_code == 403
        assert (await decide(client, url, who=STRANGER)).status_code == 403
        responses = await asyncio.gather(decide(client, url), decide(client, url, "reject"))
        assert sorted(r.status_code for r in responses) == [202, 409]
        assert (await poll(client, url))["status"] == (
            "completed" if responses[0].status_code == 202 else "rejected"
        )
