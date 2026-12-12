"""One synthetic goal across five arms. HTTP fixtures by default, explicit opt-in for Groq."""

import json
import os
import time
from pathlib import Path
from uuid import UUID

import pytest
from dotenv import dotenv_values
from pydantic import SecretStr

from app.ai_engineering import factory
from app.core.config import settings
from app.services.agent_service import execute
from tests.ablation import GOALS, scenario
from tests.conftest import auth
from tests.test_personalization import API
from tests.test_personalization import model as model_fixture  # noqa: F401
from tests.test_routing import wire as wire_fixture  # noqa: F401


class Observed(factory.Inference):
    def __init__(self):
        super().__init__()
        self.tasks = []
        self.lookups = []
        self.shown = []

    async def generate(self, schema, instruction, data):
        if schema.__name__ in ("Plan", "Story", "Match"):
            self.shown.append(
                data.get("confirmed_presentation_preferences", {}).get("matching") == "two_choices"
            )
        result = await super().generate(schema, instruction, data)
        if schema.__name__ == "Plan":
            self.tasks = result.tasks
        return result

    async def select(self, tools, data):
        result = await super().select(tools, data)
        self.lookups.extend(c["name"] for c in result)
        return result


def measure(index, model, result, hits):
    plan = result.get("plan") or {}
    exercises = plan.get("exercises", [])
    school = index in (0, 6)
    required = {"exercise", "story"} if school else {"exercise"}
    attempts = [a for event in model.events for a in event["attempts"]]

    def tokens(key):
        if attempts and all(a.get(key) is not None for a in attempts):
            return sum(a[key] for a in attempts)
        return None

    ready = result.get("status") == "awaiting_approval"
    return {
        "draft_ready": ready,
        "tasks_match": set(model.tasks) == required,
        "resources_complete": ready
        and bool(exercises)
        and (not school or bool(plan["stories"]))
        and not plan["media_requirements"],
        "reuse_only": ready and bool(plan["reused_vocabulary"]) and not plan["proposed_vocabulary"],
        "selected_tools": model.lookups,
        "tasks": model.tasks,
        "invalid_output_calls": sum(
            e["outcome"] in ("invalid_tools", "invalid_schema") for e in model.events
        ),
        "model_calls": len(attempts),
        "rate_limits": sum(e["rate_limits"] for e in model.events),
        "input_tokens": tokens("input_tokens"),
        "output_tokens": tokens("output_tokens"),
        "preference_shown": bool(model.shown) and all(model.shown),
        "two_choices": len(exercises[0]["choices"]) == 2 if school and exercises else None,
        "cache_hits": sum(hits),
        "lookups": len(hits),
    }


@pytest.fixture
def transport(request, monkeypatch):
    if os.getenv("KELMA_ABLATION") != "groq":
        request.getfixturevalue("wire_fixture")
        return None
    from tests.optimization import Budget

    key = dotenv_values(".env").get("GROQ_API_KEY")
    assert key
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr(key))
    folder = Path(os.environ["KELMA_BUDGET_DIR"])
    assert folder.is_dir()
    budget = Budget(folder)
    if budget.remaining < 4:
        pytest.skip("Budget closed or insufficient for one arm")
    return folder


@pytest.mark.parametrize("arm", list("ABCDE"))
async def test_comparison(arm, transport, client, seeded, db, monkeypatch, model):
    index = int(os.environ.get("KELMA_CASE", "0"))
    assert 0 <= index < len(GOALS)
    observer = Observed()
    async with scenario(arm, client, seeded, db, monkeypatch, model) as (saver, hits):
        monkeypatch.setattr(settings, "LLM_PROVIDER", "groq")
        monkeypatch.setattr(settings, "LLM_MODEL", factory.FAST)
        monkeypatch.setattr(settings, "LLM_TEMPERATURE", 0.2)
        monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 0)
        monkeypatch.setattr(settings, "AGENT_MODEL_CALL_LIMIT", 4)
        monkeypatch.setattr(settings, "AGENT_MAX_REPAIR_ATTEMPTS", 0)
        start = time.monotonic()
        response = await client.post(
            API + "/agents/plan",
            headers=auth(),
            json={"child_id": str(seeded["child_id"]), "goal": GOALS[index]["input"]},
        )
        run = response.json()["data"]["run_id"]
        from contextlib import nullcontext

        from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError

        from tests.optimization import bounded_transport

        failure = None
        with bounded_transport(transport) if transport else nullcontext():
            try:
                await execute(UUID(run), saver, model=observer)
            except (ModelCallLimitExceededError, factory.ProviderError) as exc:
                failure = type(exc).__name__
        result = (await client.get(API + "/agents/runs/" + run, headers=auth())).json()["data"]
        row = {
            "arm": arm,
            "case": index,
            "failure": failure,
            "seconds": round(time.monotonic() - start, 4),
            **measure(index, observer, result, hits),
        }
        print(json.dumps(row))
        if transport:
            (transport / f"case-{index}-{arm}.json").write_text(json.dumps(row, indent=2))
        else:
            assert row["draft_ready"] and row["selected_tools"] == ["search_pictograms"]
            assert (
                row["model_calls"] == 4 and row["input_tokens"] == 40 and row["output_tokens"] == 16
            )
            if index == 0:
                assert row["resources_complete"] and row["tasks_match"] and row["two_choices"]
                assert row["preference_shown"] == (arm in "BE")
