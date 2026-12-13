"""Fault injection at the model and speech boundaries of real persisted workflows."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update

from app.core.config import settings
from app.main import app
from app.models import AgentRun, ChildAccess, CommunicationEvent
from app.services import speech_practice_service as practice
from tests.conftest import STRANGER, auth
from tests.test_events import event
from tests.test_personalization import API, GOAL, decide, plan, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401
from tests.test_speech_practice import post_attempt, wav


@pytest.mark.parametrize("fault", ["planner", "retrieval"])
async def test_invalid_model_response_exhausts_only_its_repair_budget(client, seeded, model, fault):
    calls = []

    async def malformed(schema, instruction, data):
        calls.append(schema.__name__)
        return schema.model_validate_json('{"words": [')

    async def unknown(tools, data):
        calls.append("retrieval")
        return [{"name": "publish_without_approval", "args": {}}]

    if fault == "planner":
        model.generate = malformed
    else:
        model.select = unknown
    async with app.router.lifespan_context(app):
        result = await poll(client, await plan(client, seeded))
    assert result["status"] == "failed"
    assert result["issues"][0]["resource"] == fault
    assert len(calls) == settings.AGENT_MAX_REPAIR_ATTEMPTS + 1
    assert result["repair_attempts"] == settings.AGENT_MAX_REPAIR_ATTEMPTS
    assert not await resources(client, seeded, "stories")
    assert not await resources(client, seeded, "exercises")


async def test_lost_response_and_concurrent_replay_preserve_one_publication(
    client, seeded, model, db
):
    body = {"child_id": str(seeded["child_id"]), "goal": GOAL, "request_id": str(uuid4())}

    async def send(**change):
        return await client.post(API + "/agents/plan", headers=auth(), json=body | change)

    async with app.router.lifespan_context(app):
        a, b = await asyncio.gather(send(), send())
        assert a.status_code == b.status_code == 202
        rid = a.json()["data"]["run_id"]
        assert rid == b.json()["data"]["run_id"]
        assert (await send(goal="other")).status_code == 409
        url = API + "/agents/runs/" + rid
        assert (await poll(client, url))["status"] == "awaiting_approval"
        assert (await decide(client, url, who=STRANGER)).status_code == 404
        assert not await resources(client, seeded, "stories")
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
        assert (await send()).json()["data"]["run_id"] == rid
        assert (await decide(client, url)).status_code == 409
    assert await db.scalar(select(func.count()).select_from(AgentRun)) == 1
    for kind in ["stories", "exercises"]:
        assert len(await resources(client, seeded, kind)) == 1


@pytest.mark.parametrize("kind", ["speech_attempt", "speech_review"])
async def test_generic_event_cannot_corrupt_coach_history(client, seeded, kind):
    body = event(seeded, str(uuid4()), event_type=kind)
    response = await client.post(API + "/events", headers=auth(), json=body)
    assert response.status_code == 422
    summary = await client.get(
        API + f"/speech/practice/{seeded['child_id']}/summary", headers=auth()
    )
    assert summary.json()["data"]["words"] == []


async def test_revocation_during_recognition_prevents_recording(client, seeded, db, monkeypatch):
    async def revoke(audio, rate):
        await db.execute(update(ChildAccess).values(deleted_at=datetime.now(UTC)))
        await db.commit()
        return ["ماء"]

    monkeypatch.setattr(practice, "recognize", revoke)
    aid = uuid4()
    response = await post_attempt(client, seeded["child_id"], "ماء", wav(), aid)
    assert response.status_code == 404
    assert not await db.scalar(
        select(CommunicationEvent).where(CommunicationEvent.client_event_id == f"speech:{aid}")
    )


async def test_retry_returns_saved_assessment_even_if_recognition_changes(
    client, seeded, monkeypatch
):
    answers = iter([["ماء"], []])

    async def recognize(audio, rate):
        return next(answers)

    monkeypatch.setattr(practice, "recognize", recognize)
    child, aid = seeded["child_id"], uuid4()
    first = await post_attempt(client, child, "ماء", wav(), aid)
    retry = await post_attempt(client, child, "ماء", wav(), aid)
    assert first.status_code == retry.status_code == 200
    assert first.json()["data"]["outcome"] == retry.json()["data"]["outcome"] == "recognized"
    summary = await client.get(API + f"/speech/practice/{child}/summary", headers=auth())
    assert summary.json()["data"]["words"][0]["attempts"] == 1


async def test_legacy_malformed_event_does_not_break_summary(client, seeded, db, caplog):
    from app.models.event import CommunicationEventType

    db.add(
        CommunicationEvent(
            child_id=seeded["child_id"],
            event_type=CommunicationEventType.SPEECH_ATTEMPT,
            client_event_id="invalid",
            occurred_at=datetime.now(UTC),
            payload={},
        )
    )
    await db.commit()
    result = await client.get(
        API + f"/speech/practice/{seeded['child_id']}/summary", headers=auth()
    )
    assert result.status_code == 200 and result.json()["data"]["words"] == []
    assert "Invalid stored speech event" in caplog.text


async def test_batch_cannot_reserve_a_speech_id(client, seeded):
    body = event(seeded, "speech:" + str(uuid4()))
    result = await client.post(API + "/events/batch", headers=auth(), json={"events": [body]})
    assert result.status_code == 422


async def test_concurrent_attempt_replay_has_one_result(client, seeded, monkeypatch):
    async def recognize(audio, rate):
        return ["ماء"]

    monkeypatch.setattr(practice, "recognize", recognize)
    child, aid = seeded["child_id"], uuid4()
    invalid = await post_attempt(client, child, "ماء", b"not audio", aid)
    assert invalid.status_code == 422
    a, b = await asyncio.gather(*(post_attempt(client, child, "ماء", wav(), aid) for _ in range(2)))
    assert a.status_code == b.status_code == 200
    assert a.json()["data"] == b.json()["data"]
    assert (await post_attempt(client, child, "خبز", wav(), aid)).status_code == 409
    summary = await client.get(API + f"/speech/practice/{child}/summary", headers=auth())
    assert summary.json()["data"]["words"][0]["attempts"] == 1
