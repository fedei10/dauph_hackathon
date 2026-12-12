from app.ai_engineering import factory
from app.main import app
from tests.conftest import STRANGER, auth
from tests.test_personalization import API, decide, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401


async def test_activity(client, seeded, monkeypatch):
    class Reporter:
        async def generate(self, schema, instruction, data):
            return schema(focus="tile_tap", next_word="عاوني")

    monkeypatch.setattr(factory, "Groq", Reporter)
    path = f"{API}/children/{seeded['child_id']}/activity-report"
    assert (await client.get(path, headers=auth(STRANGER))).status_code == 404
    result = (await client.get(path, headers=auth())).json()["data"]
    assert result["counts"]["tile_tap"] == 5
    assert "5" in result["summary"] and "عاوني" in result["next_goal"]


async def test_suggestions(client, seeded):
    path = f"{API}/children/{seeded['child_id']}/suggestions"
    data = (
        await client.post(path, json={"sentence": "أنا نحب", "context": "drink"}, headers=auth())
    ).json()["data"]
    assert data[0]["label"] == "ماء" and len(data) == 3
    assert all(r["vocabulary_id"] for r in data)
    assert "نحب" not in [r["label"] for r in data]


async def test_adapt():
    from app.services import support

    history = [{"ended_at": None, "hints": 1}, {"ended_at": "2026-12-12", "hints": 0}]
    assert support.adapt(history, {})["proposed_choices"] is None
    proposal = support.adapt(history, {"min_choices": 3, "max_choices": 4})
    assert proposal == {"attempts": 2, "completed": 1, "hints": 1, "proposed_choices": 3}


async def test_routine(client, seeded, model):
    async with app.router.lifespan_context(app):
        res = await client.post(
            API + "/agents/plan",
            json={
                "child_id": str(seeded["child_id"]),
                "goal": "Classroom routine",
                "kind": "routine",
            },
            headers=auth(),
        )
        assert res.status_code == 202
        url = API + "/agents/runs/" + res.json()["data"]["run_id"]
        draft = await poll(client, url)
        assert draft["plan"]["stories"][0]["kind"] == "routine" and not draft["plan"]["exercises"]
        assert not await resources(client, seeded, "stories")
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
        [routine] = await resources(client, seeded, "stories")
        assert all(p["audio_id"] and p["pictogram_id"] for p in routine["pages"])
