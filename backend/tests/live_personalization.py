"""Opt in by explicit file name only. Same local, resettable database as pytest."""

import asyncio
import os
from uuid import UUID

import pytest
from dotenv import dotenv_values
from pydantic import SecretStr

from app.ai_engineering.factory import tracer
from app.core.config import settings
from app.services.agent_service import checkpoints, execute
from tests.conftest import auth
from tests.test_personalization import API, decide, plan, poll, resources


@pytest.fixture
def synthetic(monkeypatch, tmp_path):
    env = dotenv_values(".env")
    for key in ("GROQ_API_KEY", "AZURE_SPEECH_KEY", "OPIK_API_KEY", "FREELLMAPI_API_KEY"):
        if env.get(key):
            monkeypatch.setattr(settings, key, SecretStr(env[key]))
    monkeypatch.setenv("OPIK_TRACK_DISABLE", "false")
    monkeypatch.setattr(settings, "OPIK_TRACK_DISABLE", False)
    monkeypatch.setattr(settings, "ALLOW_DEMO_SYMBOLS", True)
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "LLM_TEMPERATURE", 0.2)
    mode = os.getenv("KELMA_LIVE_MODE", "groq")
    assert mode in ("groq", "freellmapi", "hybrid")
    monkeypatch.setattr(settings, "LLM_PROVIDER", mode)
    monkeypatch.setattr(settings, "LLM_DYNAMIC_ROUTING_ENABLED", True)
    if mode == "hybrid":
        import httpx

        from app.ai_engineering import factory

        def limited(name, *, http):
            async def respond(request):
                return httpx.Response(
                    429,
                    headers={"retry-after": "60"},
                    json={"error": {"message": "synthetic rate limit"}},
                )

            return factory.ChatGroq(
                api_key="dummy",
                model=name,
                max_retries=0,
                http_async_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
            )

        monkeypatch.setattr(factory, "model", limited)


async def test_synthetic_adam(synthetic, seeded, client):
    url = await plan(client, seeded)
    rid = url.split("/")[-1]
    print("synthetic run", rid, flush=True)

    async def tick():
        cb = tracer(rid, synthetic=True)
        async with checkpoints() as saver:
            await execute(UUID(rid), saver, callbacks=[cb] if cb else [])
        if cb:
            await asyncio.to_thread(cb.flush)
        return await poll(client, url)

    draft = await tick()
    assert draft["status"] == "awaiting_approval", draft
    review = draft["plan"]
    if review["media_requirements"] or not review["stories"] or not review["exercises"]:
        # Script the adult's revision request for this synthetic case only.
        print("revision requested", review["media_requirements"], flush=True)
        response = await client.post(
            url + "/revise",
            headers=auth(),
            json={
                "draft_version": draft["draft_version"],
                "feedback": "Use only the existing target عاوني. Keep the teacher and exercise as story context. Include both a classroom story and a matching exercise. No new tiles.",
            },
        )
        assert response.status_code == 202
        draft = await tick()
        assert draft["status"] == "awaiting_approval" and draft["draft_version"] == 2
        review = draft["plan"]
    print(
        "draft",
        len(review["reused_vocabulary"]),
        len(review["stories"]),
        len(review["exercises"]),
        review["media_requirements"],
    )
    assert review["reused_vocabulary"] and review["stories"] and review["exercises"]
    assert not review["media_requirements"]
    assert (await decide(client, url, v=draft["draft_version"])).status_code == 202
    published = await tick()
    assert published["status"] == "completed"
    [story] = await resources(client, seeded, "stories")
    [exercise] = await resources(client, seeded, "exercises")
    assert exercise["choices"][exercise["correct_choice_index"]]["label"] == exercise["target_word"]
    audio = await client.get(API + "/speech/" + story["pages"][0]["audio_id"], headers=auth())
    assert audio.status_code == 200 and audio.content
    print("published", len(story["pages"]), len(exercise["choices"]), len(audio.content))
    import opik

    matches = await asyncio.to_thread(
        opik.Opik().search_traces,
        project_name=settings.OPIK_PROJECT_NAME,
        filter_string=f'thread_id = "{rid}"',
        wait_for_at_least=draft["draft_version"] + 1,
        wait_for_timeout=30,
    )
    print("Opik API readback", len(matches))
    assert len(matches) >= draft["draft_version"] + 1
    spans = await asyncio.to_thread(
        opik.Opik().search_spans,
        project_name=settings.OPIK_PROJECT_NAME,
        trace_id=min(matches, key=lambda t: t.start_time).id,
    )
    routes = [s.metadata["routing"] for s in spans if (s.metadata or {}).get("routing")]
    assert {r["node"] for r in routes} >= {"planner", "retrieval"}
    assert all(r["run_id"] == rid for r in routes)
    if settings.LLM_PROVIDER == "hybrid":
        assert any(r.get("fallback_reason") == "429" for r in routes)
    if settings.LLM_PROVIDER != "groq":
        assert all(r["attempts"][-1]["provider"] not in {"groq", "unknown"} for r in routes)
