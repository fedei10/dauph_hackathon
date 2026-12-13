"""Network-free tests through the actual LangChain clients and SDKs."""

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from app.ai_engineering import factory, gateway
from app.ai_engineering.graphs.personalization import LOOKUPS
from app.ai_engineering.state import Plan
from app.core.config import settings
from app.services.agent_service import checkpoints, execute
from tests.test_personalization import FakeModel, decide, plan, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401


@pytest.fixture
def wire(monkeypatch, tmp_path):
    factory.cooldowns.cache_clear()
    registry = gateway.Registry(
        base_url="http://localhost:3001/v1",
        models={
            "fixture": gateway.Verified(
                routes={"fixture/served"}, capabilities=set.union(*gateway.REQUIRED.values())
            )
        },
        profiles={"auto:" + p: ["fixture"] for p in gateway.PROFILE.values()},
    )
    path = tmp_path / "registry.json"
    path.write_text(registry.model_dump_json())
    for key, value in {
        "FREELLMAPI_API_KEY": SecretStr("dummy"),
        "GROQ_API_KEY": SecretStr("dummy"),
        "FREELLMAPI_REGISTRY": path,
        "FREELLMAPI_BASE_URL": registry.base_url,
        "FREELLMAPI_MODEL": "auto",
        "LLM_PROVIDER": "hybrid",
        "LLM_TIMEOUT": 5,
    }.items():
        monkeypatch.setattr(settings, key, value)
    state = SimpleNamespace(
        calls=[],
        errors=[],
        registry=registry,
        headers={"retry-after": "0"},
        via="fixture/served",
        duplicate=False,
    )

    async def respond(self, request):
        if request.method == "GET":
            assert request.url.params["execution_status"] == "ready"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "fixture", "available": True, "execution_status": "ready"},
                        {"id": "other", "available": True, "execution_status": "exhausted"},
                        {"id": "auto", "available": True},
                    ]
                },
            )
        data = json.loads(request.content)
        state.calls.append((request.url.host, data["model"]))
        if state.errors:
            error = state.errors.pop(0)
            if error == "timeout":
                raise httpx.ReadTimeout("slow", request=request)
            if error == "offline":
                raise httpx.ConnectError("offline", request=request)
            if error == "hang":
                await asyncio.sleep(10)
            if error:
                return httpx.Response(
                    error,
                    json={"error": {"message": "private provider error"}},
                    headers=state.headers,
                )
        message = {"role": "assistant", "content": ""}
        if any(t["function"]["name"] == "Preference" for t in data.get("tools", [])):
            message["tool_calls"] = [
                {
                    "id": "proposed",
                    "type": "function",
                    "function": {
                        "name": "Preference",
                        "arguments": json.dumps({"topic": "school", "value": "two_choices"}),
                    },
                }
            ]
        elif "tools" in data:
            assert {t["function"]["name"] for t in data["tools"]} == set(LOOKUPS)
            message["tool_calls"] = [
                {
                    "id": str(i),
                    "type": "function",
                    "function": {"name": "search_pictograms", "arguments": '{"query":"help"}'},
                }
                for i in range(2 if state.duplicate else 1)
            ]
        else:
            from app.ai_engineering import state as schemas

            spec = data["response_format"]["json_schema"]
            assert spec["strict"]
            message["content"] = (
                await FakeModel().generate(getattr(schemas, spec["name"]), "", {})
            ).model_dump_json()
        return httpx.Response(
            200,
            headers={
                "X-Routed-Via": state.via,
                "X-Fallback-Trail": "other/model key1=rate_limit",
                "set-cookie": "private",
            },
            json={
                "id": "abc",
                "model": "served",
                "created": 1,
                "object": "chat.completion",
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", respond)
    return state


async def generate(llm):
    return await llm.generate(Plan, "Plan", {})


@pytest.mark.parametrize("provider", ["groq", "freellmapi"])
async def test_langmem_bound_tools_through_chat_clients(wire, monkeypatch, provider):
    from langchain_core.messages import HumanMessage

    from app.ai_engineering import preferences

    monkeypatch.setattr(settings, "LLM_PROVIDER", provider)
    async with factory.memory_model() as model:
        rows = await preferences.extract(
            model, [HumanMessage(id="1", content="Always offer two options at school")], []
        )
    assert rows == [preferences.Preference(topic="school", value="two_choices")]
    assert len(wire.calls) == 1


async def test_native_model_and_tool_limits(wire, monkeypatch):
    from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
    from langchain.agents.middleware.tool_call_limit import ToolCallLimitExceededError

    from app.ai_engineering.context import Scope

    monkeypatch.setattr(settings, "AGENT_MODEL_CALL_LIMIT", 1)
    llm = factory.create()
    await generate(llm)
    with pytest.raises(ModelCallLimitExceededError):
        await generate(llm)
    assert len(wire.calls) == 1
    monkeypatch.setattr(settings, "AGENT_MODEL_CALL_LIMIT", 5)
    monkeypatch.setattr(settings, "AGENT_MAX_ITERATIONS", 1)
    catalog = Scope(UUID(int=1), UUID(int=2)).tools()
    tools = [catalog[name] for name in LOOKUPS]
    await llm.select(tools, {})
    with pytest.raises(ToolCallLimitExceededError):
        await llm.select(tools, {})
    assert len(wire.calls) == 3


async def test_memory_respects_limits_and_verified_gateway(wire, monkeypatch):
    import groq
    import openai

    wire.errors = [429]
    wire.headers = {"retry-after": "30"}
    with pytest.raises(groq.RateLimitError):
        async with factory.memory_model() as model:
            await model.ainvoke("synthetic")
    assert len(wire.calls) == 1
    wire.via = "unexpected/provider"
    # The OpenAI client wraps HTTP hook failures in its transport error.
    with pytest.raises(openai.APIConnectionError):
        async with factory.memory_model() as model:
            await factory.bind(model, Plan, None).ainvoke("synthetic")
    assert wire.calls[-1] == ("localhost", "auto:kelma-tools")
    factory.cooldowns.cache_clear()


async def test_catalog_and_explicit(wire, monkeypatch):
    assert list(await gateway.discover()) == ["fixture"]
    monkeypatch.setattr(settings, "LLM_PROVIDER", "freellmapi")
    monkeypatch.setattr(settings, "FREELLMAPI_MODEL", "fixture")
    assert (await generate(factory.create())).words == ["عاوني"]
    assert wire.calls == [("localhost", "fixture:served")]
    monkeypatch.setattr(settings, "FREELLMAPI_ENABLED", False)
    with pytest.raises(factory.ProviderError):
        await generate(factory.create())


@pytest.mark.parametrize("error", [429, 500, 502, 503, 504, "timeout", "offline"])
async def test_fallback_and_metadata(wire, error):
    wire.errors = [error]
    llm = factory.create()
    assert (await generate(llm)).words == ["عاوني"]
    assert wire.calls == [("api.groq.com", factory.PRIMARY), ("localhost", "auto:kelma-reasoning")]
    [event] = llm.events
    assert event["retry_count"] == 1 and event["fallback_reason"] == (
        "connection" if error == "offline" else str(error)
    )
    assert event["rate_limits"] == int(error == 429)
    step = event["attempts"][-1]
    assert step["provider"] == "fixture" and step["served_model"] == "served"
    assert step["gateway_trail"] == [("other/model", "rate_limit")]
    assert step["input_tokens"] == 10 and step["output_tokens"] == 4
    assert "private" not in json.dumps(event)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
async def test_no_retry_on_rejection(wire, status):
    wire.errors = [status]
    with pytest.raises(factory.ProviderError):
        await generate(factory.create())
    assert len(wire.calls) == 1


@pytest.mark.parametrize(
    "issue", ["untested", "groq", "auto", "empty", "ambiguous", "wrong_instance"]
)
async def test_reject_unsafe_route(wire, issue, monkeypatch):
    reg = wire.registry
    if issue == "untested":
        reg.models["fixture"].capabilities.remove("Plan")
    if issue == "groq":
        reg.models["fixture"].routes.add("groq/same")
    if issue == "auto":
        reg.profiles.clear()
    if issue == "empty":
        reg.profiles["auto:kelma-reasoning"] = []
    if issue == "ambiguous":
        monkeypatch.setattr(settings, "FREELLMAPI_MODEL", "fixture")
        reg.models["fixture"].routes.add("other/another")
    if issue == "wrong_instance":
        reg.base_url = "http://elsewhere/v1"
    settings.FREELLMAPI_REGISTRY.write_text(reg.model_dump_json())
    with pytest.raises(factory.ProviderError):
        gateway.choose("planner")
    assert not wire.calls


async def test_gateway_down(wire):
    wire.errors = [429, "offline"]
    wire.headers = {"retry-after": "120"}
    with pytest.raises(factory.ProviderError):
        await generate(factory.create())
    assert len(wire.calls) == 2


async def test_gateway_down_direct_recovers(wire):
    wire.errors = [429, "offline"]
    await generate(factory.create())
    assert [host for host, _ in wire.calls] == ["api.groq.com", "localhost", "api.groq.com"]


async def test_max_attempts(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_FALLBACK_ENABLED", False)
    wire.errors = [503] * 5
    with pytest.raises(factory.ProviderError):
        await generate(factory.create())
    assert len(wire.calls) == 3


async def test_no_calls_when_daily_limit_exceeds_deadline(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq")
    wire.headers = {"retry-after": "392"}
    wire.errors = [429]
    for _ in range(2):
        with pytest.raises(factory.ProviderError, match="cooldown"):
            await generate(factory.create())
    assert len(wire.calls) == 1


async def test_zero_additional_attempts(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 0)
    wire.errors = [429]
    with pytest.raises(factory.ProviderError):
        await generate(factory.create())
    assert len(wire.calls) == 1


async def test_cooldown(wire):
    wire.errors = [429]
    wire.headers = {"Retry-After": "90"}
    llm = factory.create()
    await generate(llm)
    await generate(llm)
    assert [x[0] for x in wire.calls] == ["api.groq.com", "localhost", "localhost"]
    assert llm.events[-1]["fallback_reason"] == "cooldown"


async def test_deadline(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_TIMEOUT", 0.15)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "freellmapi")
    wire.errors = ["hang"]
    llm = factory.create()
    with pytest.raises(factory.ProviderError, match="deadline"):
        await generate(llm)
    assert llm.events[-1]["seconds"] < 1


async def test_reject_drift(wire):
    wire.errors = [429]
    wire.via = "groq/other"
    with pytest.raises(factory.ProviderError, match="Unverified"):
        await generate(factory.create())


async def test_switch_resume_once(client, seeded, model, wire, monkeypatch):
    from app.ai_engineering.context import Scope

    calls = []
    read = Scope.read

    async def capture(self, db, user, name, **kw):
        calls.append(name)
        return await read(self, db, user, name, **kw)

    monkeypatch.setattr(Scope, "read", capture)
    wire.errors = [None, 429]
    wire.headers = {"retry-after": "60"}
    wire.duplicate = True
    url = await plan(client, seeded)
    rid = UUID(url.split("/")[-1])
    async with checkpoints() as saver:
        await execute(rid, saver)
    assert (await poll(client, url))["status"] == "awaiting_approval"
    assert calls.count("search_pictograms") == 1
    assert [m for host, m in wire.calls if host == "localhost"] == [
        "auto:kelma-tools",
        "auto:kelma-multilingual",
        "auto:kelma-structured",
    ]
    assert (await decide(client, url)).status_code == 202
    async with checkpoints() as saver:
        await execute(rid, saver)
        await execute(rid, saver)
    assert (await poll(client, url))["status"] == "completed"
    assert (await decide(client, url)).status_code == 409
    assert len(await resources(client, seeded, "stories")) == 1
    assert len(await resources(client, seeded, "exercises")) == 1
    assert calls.count("search_pictograms") == 1 and len(wire.calls) == 5


async def test_auto_pins_exclude_cooled_models_across_runs(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "freellmapi")
    monkeypatch.setattr(settings, "LLM_DYNAMIC_ROUTING_ENABLED", True)
    wire.registry.profiles.clear()
    wire.registry.models["first"] = gateway.Verified(
        routes={"fixture/other"}, capabilities=gateway.REQUIRED["planner"]
    )
    settings.FREELLMAPI_REGISTRY.write_text(wire.registry.model_dump_json())
    wire.errors = [429]
    wire.headers = {"retry-after": "90"}
    wire.via = "fixture/other"
    await generate(factory.create())
    await generate(factory.create())
    assert [m for _, m in wire.calls] == ["fixture:served", "fixture:other", "fixture:other"]


def test_provider_generated_invalid_output_is_repaired_by_graph_only():
    error = SimpleNamespace(status_code=400, body={"error": {"code": "tool_use_failed"}})
    with pytest.raises(factory.InvalidOutput):
        factory.failure(error)


def test_profile_provisioning(wire):
    from scripts.gateway_profiles import configure

    profiles = []

    def respond(req):
        if req.url.path == "/models":
            return httpx.Response(
                200, json=[{"id": 7, "enabled": True, "platform": "fixture", "modelId": "served"}]
            )
        if req.url.path == "/profiles":
            if req.method == "GET":
                return httpx.Response(200, json=profiles)
            body = json.loads(req.content)
            assert body["empty"]
            profiles.append(
                {"id": len(profiles) + 1, "name": body["name"], "auto_include_new_models": 0}
            )
            return httpx.Response(201, json=profiles[-1])
        if req.method == "PUT":
            assert json.loads(req.content) == [{"modelDbId": 7, "priority": 1, "enabled": True}]
            return httpx.Response(200, json={})
        return httpx.Response(
            200, json=[{"enabled": True, "platform": "fixture", "model_id": "served"}]
        )

    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://localhost") as admin:
        configure(admin, wire.registry)
        configure(admin, wire.registry)
    assert len(profiles) == len(wire.registry.profiles) == 5


def test_langsmith_node_enrichment(monkeypatch):
    attached = {}
    cb = SimpleNamespace(annotate=lambda rid, key, event: attached.update({key: event}))
    manager = SimpleNamespace(parent_run_id="node", handlers=[cb])
    monkeypatch.setattr(
        factory,
        "ensure_config",
        lambda: {"metadata": {"agent_run_id": "synthetic"}, "callbacks": manager},
    )
    factory.record({"node": "planner"})
    assert attached == {"routing": {"node": "planner", "run_id": "synthetic"}}


def test_repair_language_and_story_quality():
    from app.ai_engineering.resources import validate

    state = {
        "context": {"get_existing_vocabulary": [{"label": "ماء"}]},
        "plan": {"words": ["ma_nichabch"], "tasks": ["story"], "objective": "refusal"},
    }
    assert "Arabic script" in validate(state, "planner")
    state["plan"]["words"] = ["لا", "يزي"]
    state["story"] = {
        "title": "سامي",
        "pages": [{"word": w, "text": w, "narration": w} for w in state["plan"]["words"]],
    }
    assert "connected scene" in validate(state, "story")
    state["exercise"] = {
        "instruction": "Tap يزي",
        "choices": ["ماء", "يزي"],
        "target": "يزي",
        "correct_choice_index": 1,
    }
    assert "Arabic script" in validate(state, "exercise")
    state["exercise"]["instruction"] = "وين يزي؟"
    assert validate(state, "exercise") is None
    # The repair prompt only sees the message, so it must name the offending choice/target.
    state["exercise"]["choices"] = ["قهوة", "يزي"]
    assert "قهوة" in validate(state, "exercise")
    state["exercise"]["target"] = "ماء من فضلك"
    assert "plan.words" in validate(state, "exercise")


async def test_direct_configured_model_reaches_groq(wire, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(settings, "LLM_MODEL", "qwen/qwen3.8-27b")
    await generate(factory.create())
    assert wire.calls == [("api.groq.com", "qwen/qwen3.8-27b")]
    assert factory.model().model_name == "qwen/qwen3.8-27b"
    async with factory.memory_model() as llm:
        assert llm.model_name == "qwen/qwen3.8-27b"


def test_revision_constrains_provider_schema_without_changing_future_requests():
    from app.ai_engineering.state import Match, Story

    requirements = {"story_pages": 2, "exercise_choices": 2, "choice_labels": ["ماء", "خبز"]}
    for model, field in ((Story, "pages"), (Match, "choices")):
        doc = factory.response_schema(model, requirements)
        array = doc["properties"][field]
        assert array["minItems"] == array["maxItems"] == 2
        if field == "choices":
            assert array["items"]["enum"] == requirements["choice_labels"]
        assert factory.response_schema(model, {}) == model.model_json_schema()


async def test_resume_checkpoint_after_provider_budget_exhausted(client, seeded, model, wire):
    """A worker interrupted in the story node must not repeat the planner or tool."""
    wire.errors = [None, None, 429, "timeout", 429]
    url = await plan(client, seeded)
    rid = UUID(url.split("/")[-1])
    async with checkpoints() as saver:
        with pytest.raises(factory.ProviderError, match="attempts exhausted"):
            await execute(rid, saver)
    assert len(wire.calls) == 2 + settings.LLM_MAX_RETRIES + 1
    assert not await resources(client, seeded, "stories")
    before = len(wire.calls)
    async with checkpoints() as saver:
        await execute(rid, saver)
    # Resume only the missing story and exercise, then stop at human approval.
    assert len(wire.calls) == before + 2
    assert (await poll(client, url))["status"] == "awaiting_approval"
    assert not await resources(client, seeded, "stories")
    assert (await decide(client, url)).status_code == 202
    async with checkpoints() as saver:
        await execute(rid, saver)
        await execute(rid, saver)
    assert (await poll(client, url))["status"] == "completed"
    assert len(await resources(client, seeded, "stories")) == 1
    assert len(await resources(client, seeded, "exercises")) == 1
