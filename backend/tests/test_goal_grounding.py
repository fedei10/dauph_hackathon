"""The planner must extend the catalog when the user supplies a new message."""

import pytest

from app.ai_engineering import pictures, resources
from app.core.config import settings
from app.main import app
from tests.conftest import auth
from tests.test_personalization import API, decide, poll
from tests.test_personalization import model as model_fixture  # noqa: F401
from tests.test_personalization import resources as published
from tests.test_pictures import png


def test_refusal_is_not_a_plan():
    bad = {
        "words": ["لا"],
        "tasks": ["exercise"],
        "objective": "Review",
        "decision_summary": "No exact match exists. The system cannot generate a valid practice activity.",
    }
    state = {"context": {"get_existing_vocabulary": [{"label": "لا"}]}, "plan": bad}
    assert resources.validate(state, "planner")
    assert resources.unrelated_draft(bad)
    assert not resources.unrelated_draft(
        {"objective": "Review", "decision_summary": "Practice choosing water"}
    )


@pytest.mark.parametrize("place", ["الجزيرة", "الحديقة"])
async def test_location_extends_catalog_and_reuses_after_approval(
    place, client, seeded, model, monkeypatch
):
    goal = "اني في " + place
    draws = []
    monkeypatch.setattr(settings, "IMAGE_GENERATION_ENABLED", True)

    async def draw(prompt):
        draws.append(prompt)
        return png(), "cloudflare", settings.IMAGE_MODEL

    monkeypatch.setattr(pictures, "draw", draw)

    async def generate(schema, instruction, data):
        if schema.__name__ == "Plan":
            if not data.get("errors"):
                return schema(
                    objective="Review",
                    words=["لا"],
                    tasks=["exercise"],
                    decision_summary="Use the available vocabulary",
                )
            assert data["requirements"]["only_target"] == place
            return schema(
                objective=goal,
                words=[place],
                tasks=["story"],
                decision_summary="Describe the place",
            )
        if schema.__name__ == "Words":
            return schema(
                items=[
                    {
                        "label": place,
                        "spoken": place,
                        "category": "places",
                        "arabic": place,
                        "english": "test place",
                        "french": "lieu",
                        "symbol": "test place",
                        "reason": "new place",
                    }
                ]
            )
        if schema.__name__ == "Story":
            return schema(
                title=place,
                pages=[{"text": t, "narration": t, "word": place} for t in [goal, "نحب " + place]],
            )
        raise AssertionError(schema.__name__)

    model.generate = generate

    async def start():
        r = await client.post(
            API + "/agents/plan",
            headers=auth(),
            json={"goal": goal, "child_id": str(seeded["child_id"])},
        )
        return API + "/agents/runs/" + r.json()["data"]["run_id"]

    async with app.router.lifespan_context(app):
        url = await start()
        draft = await poll(client, url)
        assert draft["status"] == "awaiting_approval", draft
        [item] = draft["plan"]["proposed_vocabulary"]
        assert (
            item["label"] == place
            and item["image_path"]
            and not draft["plan"]["media_requirements"]
        )
        assert (
            await client.get(API + "/pictograms/" + item["pictogram_id"] + "/image", headers=auth())
        ).status_code == 200
        assert not await published(client, seeded, "stories")
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
        again = await poll(client, await start())
        assert again["plan"]["reused_vocabulary"][0]["pictogram_id"] == item["pictogram_id"]
        assert len(draws) == 1


async def test_worker_langsmith_callback_excludes_child_data(client, seeded, model, monkeypatch):
    import json

    from langsmith import Client
    from pydantic import SecretStr

    from app.ai_engineering import factory, tracing
    from tests.test_personalization import GOAL, plan

    records = []
    sdk = Client(api_key="synthetic", api_url="http://localhost:9999", auto_batch_tracing=False)

    def capture(self, *args, **kwargs):
        records.append(kwargs)

    monkeypatch.setattr(Client, "create_run", capture)
    monkeypatch.setattr(Client, "update_run", capture)
    monkeypatch.setattr(tracing, "client", lambda: sdk)
    monkeypatch.setattr(settings, "LANGSMITH_API_KEY", SecretStr("test"))
    monkeypatch.setattr(settings, "LANGSMITH_TRACING", True)
    original = model.generate

    async def generate(schema, instruction, data):
        factory.record(
            {
                "node": "planner",
                "attempts": [{"served_model": "synthetic-model", "secret": "private"}],
            }
        )
        factory.record(
            {"node": "pictures", "images": [{"label": "private", "status": 429}]}, key="images"
        )
        return await original(schema, instruction, data)

    model.generate = generate
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        assert (await poll(client, url))["status"] == "awaiting_approval"
        assert (await decide(client, url, "reject")).status_code == 202
        assert (await poll(client, url))["status"] == "rejected"
    serialized = json.dumps(records, default=str, ensure_ascii=False)
    assert "synthetic-model" in serialized and '"status": 429' in serialized
    assert url.split("/")[-1] in serialized and "planner" in serialized
    assert not any(s in serialized for s in (GOAL, str(seeded["child_id"]), "عاوني", "private"))
    assert len([r for r in records if r.get("name") == "personalization"]) >= 2


async def test_older_refusal_draft_can_only_be_revised_or_rejected(client, seeded, model, db):
    from uuid import UUID

    from app.models import AgentRun, LearningPlan
    from tests.test_personalization import plan

    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        draft = await poll(client, url)
        run = await db.get(AgentRun, UUID(draft["run_id"]))
        row = await db.get(LearningPlan, UUID(draft["draft_id"]))
        row.plan = {
            **row.plan,
            "decision_summary": "The system cannot generate a valid practice activity.",
        }
        run.output = {**run.output, "plan": row.plan}
        await db.commit()
        assert (await poll(client, url))["needs_revision"]
        for action in ("approve", "complete-media"):
            assert (await decide(client, url, action)).status_code == 409
        assert (await decide(client, url, "revise")).status_code == 202
        revised = await poll(client, url)
        assert revised["draft_version"] == 2 and not revised["needs_revision"]


def test_place_prompt_uses_distinct_pages_and_preserves_explicit_count():
    for feedback, n in (("", 2), ("three story pages", 3)):
        req = resources.goal_requirements("راني في المدرسة", feedback, {"مدرسة"}, "practice")
        assert req["story_pages"] == n and req["only_target"] == "مدرسة"
        err = resources.validate(
            {
                "requirements": req,
                "plan": {"words": ["مدرسة"]},
                "context": {"get_existing_vocabulary": []},
                "story": {"title": "مدرسة", "pages": [{"text": "أنا في المدرسة"}] * n},
            },
            "story",
        )
        assert "Repeated page" in err
