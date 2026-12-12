import asyncio
from uuid import UUID, uuid4

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select

from app.ai_engineering import preferences
from app.ai_engineering.context import Scope
from app.ai_engineering.context_controls import compact, redact
from app.core.config import settings
from app.main import app
from app.models import PreferenceMemory, User
from app.services import preference_service
from tests.conftest import CAREGIVER, STRANGER, auth
from tests.test_personalization import API, decide, plan, poll
from tests.test_personalization import model as model_fixture  # noqa: F401


class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, *args, **kwargs):
        return self


def fake_model(topic="school", value="two_choices"):
    return ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "Preference", "args": {"topic": topic, "value": value}, "id": "fake"}
                ],
            )
        ]
    )


async def test_real_langmem_one_step():
    result = await preferences.extract(
        fake_model(), [HumanMessage(content="Use two choices at school", id="1")], []
    )
    assert result == [preferences.Preference(topic="school", value="two_choices")]
    duplicate = await preferences.extract(
        fake_model(), [HumanMessage(content="Two choices at school", id="2")], [("0", result[0])]
    )
    assert duplicate == []
    with pytest.raises(ValueError):
        preferences.Preference(topic="general", value="clinical_diagnosis")
    with pytest.raises(ValueError):
        preferences.Preference(topic="general", value="two_choices", role="owner")


def test_redact_and_compact():
    assert "private@example.com" not in redact("hello private@example.com")
    data = compact(
        {
            "goal": "عاوني",
            "feedback": "word for word",
            "active_goals": [{"title": str(i) * 60} for i in range(25)],
        }
    )
    assert data["goal"] == "عاوني" and data["feedback"] == "word for word"
    assert 0 < len(data["active_goals"]) < 25
    assert data["active_goals"][0] == "0" * 60


async def test_long_evidence_uses_langmem_summary():
    desired = fake_model()
    desired.responses.insert(0, AIMessage(content="The caregiver prefers two options at school."))
    history = [HumanMessage(content="Two choices at school. " * 35, id=str(i)) for i in range(6)]
    result = await preferences.extract(desired, history, [])
    assert result == [preferences.Preference(topic="school", value="two_choices")]


async def test_exact_cache_contains_no_grant_or_row(monkeypatch):
    calls = []

    def classify(state):
        calls.append(1)
        return {"topic": "school", "score": 0.7}

    monkeypatch.setattr(preferences, "classify", classify)
    monkeypatch.setattr(preferences, "lookup", preferences.classifier())
    assert not (await preferences.rank("lesson"))[1]
    assert (await preferences.rank("lesson"))[1]
    assert not (await preferences.rank("different lesson"))[1]
    assert not (await preferences.rank("lesson", partition="other"))[1]
    assert len(calls) == 3


async def test_retry_only_transient_reads():
    from langchain_core.runnables import RunnableLambda
    from sqlalchemy.exc import OperationalError

    from app.ai_engineering.context_controls import safe_read

    calls = []

    async def read(value):
        calls.append(value)
        if value == "denied":
            raise PermissionError()
        if len(calls) == 1:
            raise OperationalError(None, None, Exception())
        return "ok"

    tool = RunnableLambda(read)
    assert await safe_read(tool, "lookup") == "ok"
    with pytest.raises(PermissionError):
        await safe_read(tool, "denied")
    assert calls == ["lookup", "lookup", "denied"]


async def test_confirmation_revocation_and_cross_run_recall(client, db, seeded, model, monkeypatch):
    from contextlib import asynccontextmanager

    from app.ai_engineering import factory

    monkeypatch.setattr(settings, "AGENT_MEMORY_ENABLED", True)
    captured = []
    original = model.generate

    async def capture(schema, instruction, data):
        if schema.__name__ == "Plan":
            captured.append(data)
        return await original(schema, instruction, data)

    model.generate = capture

    @asynccontextmanager
    async def memory_model():
        yield fake_model()

    def classify(state):
        return {"topic": "school", "score": 0.8}

    monkeypatch.setattr(factory, "memory_model", memory_model)
    monkeypatch.setattr(preferences, "classify", classify)
    monkeypatch.setattr(preferences, "lookup", preferences.classifier())
    path = f"{API}/children/{seeded['child_id']}/memories"
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        await poll(client, url)
        assert (await client.get(path, headers=auth())).json()["data"] == []
        assert (
            await client.post(
                url + "/approve",
                headers=auth(),
                json={"draft_version": 1, "feedback": "Always use two choices at school"},
            )
        ).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
        for _ in range(100):
            rows = (await client.get(path, headers=auth())).json()["data"]
            if rows:
                break
            await asyncio.sleep(0.05)
        [row] = rows
        assert row["status"] == "pending" and row["source_run_id"] == url.split("/")[-1]
        scope = Scope(
            seeded["child_id"],
            await db.scalar(select(User.id).where(User.clerk_user_id == CAREGIVER)),
        )
        await preference_service.propose(scope, UUID(row["source_run_id"]))
        assert len((await db.scalars(select(PreferenceMemory))).all()) == 1
        assert not (await preference_service.recall(scope, "school"))[0]
        review = path + "/" + row["id"] + "/review"
        assert (await client.get(path, headers=auth(STRANGER))).status_code == 404
        assert (
            await client.post(review, headers=auth(STRANGER), json={"action": "approve"})
        ).status_code == 404
        assert (
            await client.post(
                review.replace(str(scope.child), str(uuid4())),
                headers=auth(),
                json={"action": "approve"},
            )
        ).status_code == 404
        replies = await asyncio.gather(
            *(client.post(review, headers=auth(), json={"action": "approve"}) for _ in range(2))
        )
        assert sorted(r.status_code for r in replies) == [200, 409]
    async with app.router.lifespan_context(app):
        second = await plan(client, seeded)
        result = await poll(client, second)
        assert second != url and result["status"] == "awaiting_approval"
        assert result["memory_cache_hits"] == 2
        assert "confirmed_presentation_preferences" not in captured[0]
        assert captured[-1]["confirmed_presentation_preferences"] == {"matching": "two_choices"}
        assert (
            await client.post(review, headers=auth(), json={"action": "revoke"})
        ).status_code == 200
        assert not (await preference_service.recall(scope, "school"))[0]


async def test_extraction_failure_does_not_break_publication(client, seeded, model, monkeypatch):
    monkeypatch.setattr(settings, "AGENT_MEMORY_ENABLED", True)

    async def broken(*args):
        raise RuntimeError()

    monkeypatch.setattr(preference_service, "propose", broken)
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        await poll(client, url)
        await decide(client, url)
        assert (await poll(client, url))["status"] == "completed"
