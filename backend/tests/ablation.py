"""Opt-in, offline mechanical comparison. Never estimates provider accuracy or actual token billing."""

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately

from app.ai_engineering import preferences
from app.ai_engineering.graphs.personalization import PROMPTS
from app.core.config import settings
from app.models import PreferenceMemory
from app.services.agent_service import checkpoints, execute
from tests.conftest import auth
from tests.test_personalization import API, FakeModel, plan
from tests.test_personalization import model as model_fixture  # noqa: F401

BASE = Path(__file__).parent
GOALS = json.loads((BASE / "synthetic_goals.json").read_text())
WORDS = ["عاوني", "ماء", "ناكل", "يوجعني", "يزي", "ما نحبش", "عاوني", "نلعب", "عاوني", "خبز"]


class Replay(FakeModel):
    def __init__(self, i):
        super().__init__()
        self.words = [WORDS[i]]
        self.tasks = ["story", "exercise"] if i in (0, 6) else ["exercise"]
        self.inputs = self.outputs = self.calls_count = 0
        self.shown = []

    def record(self, instruction, data, output):
        self.calls_count += 1
        self.inputs += count_tokens_approximately(
            [
                SystemMessage(content=instruction),
                HumanMessage(content=json.dumps(data, ensure_ascii=False, separators=(",", ":"))),
            ]
        )
        self.outputs += count_tokens_approximately(
            [AIMessage(content=json.dumps(output, ensure_ascii=False, separators=(",", ":")))]
        )
        return output

    async def select(self, tools, data):
        return self.record("", data, await super().select(tools, data))

    async def generate(self, schema, instruction, data):
        self.shown.append(
            data.get("confirmed_presentation_preferences") == {"matching": "two_choices"}
        )
        word = self.words[0]
        if schema.__name__ == "Match":
            out = schema(
                instruction=f"وين {word}؟",
                target=word,
                choices=["نحب", word],
                correct_choice_index=1,
            )
        else:
            out = await super().generate(schema, instruction, data)
            if schema.__name__ == "Plan":
                out.objective = data["goal"]
        self.record(instruction, data, out.model_dump(mode="json"))
        return out


@asynccontextmanager
async def scenario(arm, client, seeded, db, monkeypatch, model):
    async with checkpoints() as saver:
        url = await plan(client, seeded)
        rid = UUID(url.split("/")[-1])
        await execute(rid, saver, model=model)
        assert (
            await client.post(url + "/approve", headers=auth(), json={"draft_version": 1})
        ).status_code == 202
        await execute(rid, saver, model=model)
        pref = PreferenceMemory(
            child_id=seeded["child_id"],
            source_run_id=rid,
            topic="school",
            aspect="matching",
            value="two_choices",
        )
        db.add(pref)
        await db.commit()
        review = f"{API}/children/{seeded['child_id']}/memories/{pref.id}/review"
        assert (
            await client.post(review, headers=auth(), json={"action": "approve"})
        ).status_code == 200
        monkeypatch.setattr(settings, "AGENT_MEMORY_ENABLED", arm in "BE")
        monkeypatch.setattr(settings, "AGENT_CONTEXT_ENABLED", arm in "CE")
        if arm in "DE":
            for node, messages in json.loads(
                (BASE / "rejected_candidates.json").read_text()
            ).items():
                text = (
                    messages[0]["content"]
                    .replace("{input.plan.words}", "plan.words")
                    .replace("{input}", "the user JSON")
                )
                monkeypatch.setitem(PROMPTS, node, (PROMPTS[node][0], text))
        preferences.index()
        monkeypatch.setattr(preferences, "lookup", preferences.classifier())
        rank = preferences.rank
        hits = []

        async def observe(goal, *, partition):
            result, hit = await rank(goal, partition=partition)
            hits.append(hit)
            return result, hit

        monkeypatch.setattr(preferences, "rank", observe)
        yield saver, hits


@pytest.mark.parametrize("arm", list("ABCDE"))
async def test_arm(arm, client, seeded, db, monkeypatch, model, tmp_path):
    rows = []
    async with scenario(arm, client, seeded, db, monkeypatch, model) as (saver, hits):
        for i, case in enumerate(GOALS):
            replay = Replay(i)
            hits.clear()
            start = time.monotonic()
            response = await client.post(
                API + "/agents/plan",
                headers=auth(),
                json={"child_id": str(seeded["child_id"]), "goal": case["input"]},
            )
            assert response.status_code == 202
            run = response.json()["data"]["run_id"]
            await execute(UUID(run), saver, model=replay)
            result = (await client.get(API + "/agents/runs/" + run, headers=auth())).json()["data"]
            elapsed = time.monotonic() - start
            ready = result["status"] == "awaiting_approval"
            assert ready, result["status"]
            assert result["memory_cache_hits"] == sum(hits)
            assert replay.shown and all(
                shown == (arm in "BE" and i in (0, 6)) for shown in replay.shown
            )
            rows.append(
                {
                    "input": case["input"],
                    "draft_ready": int(ready),
                    "seconds": round(elapsed, 4),
                    "scripted_calls": replay.calls_count,
                    "approx_input": replay.inputs,
                    "approx_output": replay.outputs,
                    "cache_hits": sum(hits),
                    "lookups": len(hits),
                    "expected": int(i in (0, 6)),
                    "preference_shown": int(all(replay.shown)),
                    "partial": int(any(replay.shown) and not all(replay.shown)),
                }
            )
    target = tmp_path / f"offline-{arm}.json"
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(target, {k: sum(r[k] for r in rows) for k in rows[0] if k != "input"})
