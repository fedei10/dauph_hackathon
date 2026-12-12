"""Opik fixtures and bounded optimizer for isolated synthetic experiments only.

Requires the optional optimization dependency group. Never import in the API worker.
"""

import json
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import httpx
from pydantic import BaseModel, ConfigDict

from app.ai_engineering.graphs.personalization import PROMPTS
from app.core.config import settings

MODEL = "groq/openai/gpt-oss-20b"
LIMIT = 24


# Groq strict structured outputs require closed objects. Narrow the optimizer's
# generic message schema to the two roles present in these Kelma prompts.
class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Message(Closed):
    role: Literal["system", "user"]
    content: str


class Candidate(Closed):
    prompt: list[Message]


class Candidates(Closed):
    prompts: list[Candidate]


def strict(schema):
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema.__name__,
            "strict": True,
            "schema": schema.model_json_schema(),
        },
    }


class Budget:
    """One serial experiment directory per approved allocation. Count failures too."""

    def __init__(self, directory: Path):
        self.ledger = directory / "requests.jsonl"
        self.stop = directory / "stop"
        self.lock = threading.Lock()

    @property
    def remaining(self):
        if self.stop.exists():
            return 0
        used = len(self.ledger.read_text().splitlines()) if self.ledger.exists() else 0
        return max(0, LIMIT - used)

    def reserve(self, request):
        if request.url.path.endswith("/chat/completions") and request.url.host != "api.groq.com":
            raise ValueError("Unexpected experiment provider")
        if request.method != "POST" or request.url.host != "api.groq.com":
            return False
        with self.lock:
            count = LIMIT - self.remaining
            if count >= LIMIT:
                raise RuntimeError("Experiment budget closed")
            if json.loads(request.content)["model"] != MODEL.removeprefix("groq/"):
                raise ValueError("Unexpected experiment model")
            with self.ledger.open("a") as f:
                f.write(json.dumps({"call": count + 1}) + "\n")
        return True

    def record(self, response):
        if response.status_code in {401, 403, 429}:
            self.stop.touch()


@contextmanager
def bounded_transport(directory):
    """Scope SDK compatibility hooks to a standalone runner, including internal retries."""
    import litellm

    budget = Budget(directory)
    send = httpx.Client.send
    asend = httpx.AsyncClient.send
    completion = litellm.completion

    def sync(self, request, **kwargs):
        counted = budget.reserve(request)
        response = send(self, request, **kwargs)
        if counted:
            budget.record(response)
        return response

    async def asynchronous(self, request, **kwargs):
        counted = budget.reserve(request)
        response = await asend(self, request, **kwargs)
        if counted:
            budget.record(response)
        return response

    def compatible(*args, **kwargs):
        kwargs.update(num_retries=0, reasoning_effort="low")
        if not isinstance(kwargs.get("response_format"), dict):
            kwargs["response_format"] = strict(Candidates)
        return completion(*args, **kwargs)

    with (
        patch.object(litellm, "completion", compatible),
        patch.object(litellm, "num_retries", 0),
        patch.object(httpx.Client, "send", sync),
        patch.object(httpx.AsyncClient, "send", asynchronous),
    ):
        yield budget


def examples(node):
    if node not in {"planner", "story"}:
        raise ValueError("Only generation tasks may be optimized")
    contexts = [
        "swimming lesson",
        "music practice",
        "a drawing task",
        "a bus ride",
        "the library",
        "the garden",
        "a puzzle",
        "lunch time",
        "a sports game",
        "a school trip",
        "a craft project",
        "the playground",
        "a shopping trip",
        "bedtime",
        "a lesson",
        "a dentist visit",
        "an outdoor walk",
        "a birthday party",
        "a museum",
        "a family visit",
    ]
    labels = {}
    rows = []
    for i, place in enumerate(contexts):
        interaction = i % 2 == 0 or node == "story"
        goal = (
            f"Ask an adult for help when confused during {place}."
            if interaction
            else f"Request water during {place}."
        )
        context = {"goal": goal, "available": ["عاوني", "ماء", "نحب", "يزي", "ما نحبش", "نلعب"]}
        if node == "story":
            context["plan"] = {"words": ["عاوني"]}
        payload = json.dumps(context, ensure_ascii=False)
        rows.append({"input": payload})
        labels[payload] = interaction
    return rows[:10], rows[10:], labels


def quality(node, payload, answer, labels):
    try:
        out = PROMPTS[node][0].model_validate_json(answer)
        if node == "planner":
            return (
                sum(
                    [
                        bool(out.words),
                        "exercise" in out.tasks,
                        ("story" in out.tasks) == labels[payload],
                        set(out.words) <= set(json.loads(payload)["available"]),
                    ]
                )
                / 4
            )
        return (
            sum(
                [
                    2 <= len(out.pages) <= 6,
                    all(p.word == "عاوني" for p in out.pages),
                    len({p.text for p in out.pages}) == len(out.pages),
                    all(len(p.text.split()) > 1 for p in out.pages),
                ]
            )
            / 4
        )
    except (ValueError, TypeError):
        return 0.0


def optimize(client, node, directory):
    """One trial on a task prompt. Return candidate text for review, never a deployment."""
    import opik_optimizer as opt
    from opik.evaluation.metrics.score_result import ScoreResult

    budget = Budget(directory)
    if budget.stop.exists() or (
        budget.ledger.exists() and len(budget.ledger.read_text().splitlines()) >= LIMIT
    ):
        raise RuntimeError("Experiment budget closed")
    train, selection, labels = examples(node)
    project = settings.OPIK_PROJECT_NAME

    def dataset(split, rows):
        ds = client.get_or_create_dataset(
            name=f"Kelma preferences {node} {split} v2", project_name=project
        )
        if not ds.get_items():
            ds.insert(rows)
        items = ds.get_items()
        if any(set(item) - {"input", "id"} for item in items) or sorted(
            item["input"] for item in items
        ) != sorted(r["input"] for r in rows):
            raise ValueError("Synthetic dataset changed")
        return ds

    def resource_quality(dataset_item, llm_output):
        value = quality(node, dataset_item["input"], llm_output, labels)
        return ScoreResult(name="resource_quality", value=value)

    schema, instruction = PROMPTS[node]
    params = {
        "temperature": 0.2,
        "max_tokens": 900,
        "num_retries": 0,
        "timeout": 25,
        "response_format": strict(schema),
    }
    prompt = opt.ChatPrompt(
        name=node, system=instruction, user="{input}", model=MODEL, model_parameters=params
    )
    with bounded_transport(directory):
        optimizer = opt.MetaPromptOptimizer(
            model=MODEL,
            model_parameters={"temperature": 0.3, "max_tokens": 1600, "timeout": 25},
            prompts_per_round=1,
            num_task_examples=2,
            enable_context=True,
            use_hall_of_fame=False,
            n_threads=1,
            verbose=0,
            skip_perfect_score=False,
        )
        result = optimizer.optimize_prompt(
            prompt=prompt,
            dataset=dataset("train", train),
            validation_dataset=dataset("selection", selection),
            metric=resource_quality,
            project_name=project,
            n_samples=1,
            max_trials=1,
            allow_tool_use=False,
            optimize_prompts="system",
        )
    trials = [
        t["candidate"][node]["messages"]
        for r in result.history
        for t in r["trials"]
        if t.get("candidate")
    ]
    return {
        "node": node,
        "initial": result.initial_score,
        "best": result.score,
        "link": result.get_run_link(),
        "candidates": trials,
    }
