"""Regression cases from the website audit, with locally signed sessions."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.main import app
from app.models import ExerciseSession
from tests.conftest import STRANGER, auth
from tests.test_personalization import API, decide, plan, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401


@pytest.mark.parametrize(
    "feedback",
    [
        "استعمل كان كلمة عاوني مع حكاية قصيرة من صفحتين وتمرين فيه زوز اختيارات عاوني وماء.",
        "Exactly two story pages and two exercise choices: عاوني and ماء.",
        "حكاية من ٢ صفحات وتمرين فيه ٢ اختيارات: عاوني، ماء.",
    ],
)
async def test_repair_ignores_neither_page_nor_choice_count(client, seeded, model, feedback):
    original = model.generate

    async def uncooperative(schema, instruction, data):
        result = await original(schema, instruction, data)
        if not data.get("feedback") or data.get("errors"):
            return result
        if schema.__name__ == "Story":
            result.pages.append(result.pages[0].model_copy(update={"text": "فهمت الدرس"}))
        if schema.__name__ == "Match":
            result.choices.append("خبز")
        return result

    model.generate = uncooperative
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
        assert (
            await client.post(
                url + "/revise", headers=auth(), json={"draft_version": 1, "feedback": feedback}
            )
        ).status_code == 202
        r = await poll(client, url)
        assert r["status"] == "awaiting_approval" and r["draft_version"] == 2, r
        assert len(r["plan"]["stories"][0]["pages"]) == 2
        assert [c["label"] for c in r["plan"]["exercises"][0]["choices"]] == ["ماء", "عاوني"]


async def test_wrong_pair_never_reaches_approval(client, seeded, model):
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        await poll(client, url)
        await client.post(
            url + "/revise",
            headers=auth(),
            json={"draft_version": 1, "feedback": "صفحتين وزوز اختيارات عاوني وخبز."},
        )
        r = await poll(client, url)
        assert r["status"] == "failed" and r["issues"][0]["resource"] == "exercise", r
        assert (await decide(client, url, v=2)).status_code == 409


@pytest.mark.parametrize(
    ("enabled", "limit", "reason"), [(False, 4, "disabled"), (True, 0, "zero_limit")]
)
async def test_disabled_completion_preserves_review(
    client, seeded, model, monkeypatch, enabled, limit, reason
):
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", enabled)
    monkeypatch.setattr(settings, "IMAGE_LIMIT", limit)
    model.words = ["عاوني", "عاونّي"]
    model.symbol = "missing-test"
    model.tasks = ["vocabulary"]
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        before = await poll(client, url)
        assert before["plan"]["media_requirements"]
        assert before.get("media_blocker") == reason
        assert (await decide(client, url, "complete-media")).status_code == 409
        assert (await poll(client, url)) == before
        assert (await decide(client, url, "reject")).status_code == 202


async def test_tutor_rounds_replay_and_child_scope(client, seeded, model, db):
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        await poll(client, url)
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
    [exercise] = await resources(client, seeded, "exercises")
    root = f"{API}/children/{seeded['child_id']}"
    session = {
        "session_id": str(uuid4()),
        "exercise_id": exercise["id"],
        "choice_count": 2,
        "correct_index": 1,
        "picks": [0],
    }

    async def send(data):
        return await client.post(root + "/exercise-sessions", headers=auth(), json=data)

    async def tutor():
        return (await client.get(root + "/tutor", headers=auth())).json()["data"]

    assert (await send(session)).status_code == 200
    assert (
        await client.post(root + "/exercise-sessions", headers=auth(STRANGER), json=session)
    ).status_code == 404
    assert (await tutor())["completed"] == 0
    assert (await send({**session, "exercise_id": str(uuid4())})).status_code == 404
    assert (await send({**session, "correct_index": 0})).status_code == 422
    completed = {**session, "picks": [0, 1]}
    for entry in (completed, completed, session):
        assert (await send(entry)).status_code == 200
    assert (await send({**completed, "picks": [1, 0]})).status_code == 422
    assert (await send({**completed, "picks": [1]})).status_code == 409
    assert (await send({**completed, "picks": [0, 0]})).status_code == 422
    for _ in range(4):
        assert (
            await send({**session, "exercise_id": None, "session_id": str(uuid4()), "picks": [1]})
        ).status_code == 200
    result = await tutor()
    assert result["attempts"] == result["completed"] == 5 and result["hints"] == 1, result
    assert len(await resources(client, seeded, "exercises")) == 1
    assert len((await db.scalars(select(ExerciseSession))).all()) == 5


async def test_invalid_response_gets_repaired_even_after_other_steps_needed_help(
    client, seeded, model
):
    """Reproduce the live classroom case with one bad response at each of three steps."""
    from app.ai_engineering.factory import InvalidOutput

    original = model.generate
    seen = set()

    async def intermittent(schema, instruction, data):
        result = await original(schema, instruction, data)
        name = schema.__name__
        if name not in seen:
            seen.add(name)
            if name == "Plan":
                result.words = []
            elif name == "Story":
                result.pages = []
            elif name == "Match":
                raise InvalidOutput("malformed reply")
        return result

    model.generate = intermittent
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
    assert model.calls == ["Plan", "Plan", "Story", "Story", "Match", "Match"]
    assert not await resources(client, seeded, "exercises")


def test_provider_cannot_omit_tasks_or_return_an_empty_routine():
    from app.ai_engineering.state import Plan, Story

    plan_schema = Plan.model_json_schema()["properties"]
    assert plan_schema["tasks"]["minItems"] == 1
    assert plan_schema["words"]["minItems"] == 1
    pages = Story.model_json_schema()["properties"]["pages"]
    assert (pages["minItems"], pages["maxItems"]) == (2, 6)


def test_requested_distractor_does_not_become_a_target():
    from app.ai_engineering import factory, resources
    from app.ai_engineering.state import Plan

    feedback = "استعمل كان كلمة ماء مع حكاية قصيرة من صفحتين وتمرين فيه زوز اختيارات ماء وخبز."
    required = resources.revision_requirements(feedback, {"ماء", "خبز"})
    spec = factory.response_schema(Plan, required)["properties"]["words"]
    assert spec["items"]["enum"] == ["ماء"]
    state = {
        "requirements": required,
        "context": {"get_existing_vocabulary": [{"label": w} for w in ["ماء", "خبز"]]},
        "plan": {"words": ["ماء", "خبز"], "tasks": ["story"], "objective": "ماء"},
    }
    assert resources.validate(state, "planner")
    state["plan"]["words"] = ["ماء"]
    assert not resources.validate(state, "planner")
