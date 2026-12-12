"""Explicit opt-in synthetic probe. No catalog entry is trusted until it passes."""

import argparse
import asyncio
import json
import re
from uuid import UUID

import httpx

from app.ai_engineering import factory, gateway
from app.ai_engineering.context import Scope
from app.ai_engineering.graphs.personalization import LOOKUPS, PROMPTS, SYSTEM
from app.ai_engineering.resources import validate
from app.ai_engineering.state import Story
from app.core.config import settings
from app.services.support import Focus


def probes():
    tools = Scope(UUID(int=0), UUID(int=0)).tools()
    goal = "Ask my teacher for help when confused by an exercise."
    labels = ["عاوني", "ماء", "نحب"]
    data = {"goal": goal, "available": labels, "plan": {"words": ["عاوني"]}}
    yield "text", None, "Return only عاوني", {}, None
    yield (
        "retrieval",
        None,
        "Search for the pictogram for help using query help.",
        data,
        [tools[k] for k in LOOKUPS],
    )
    for node, (schema, instruction) in PROMPTS.items():
        payload = dict(data)
        if node == "planner":
            payload.pop("plan")
        if node == "vocabulary":
            payload.update(missing=["نلعب"], plan={"words": ["نلعب"]}, goal="Ask to play.")
        yield node, schema, SYSTEM + instruction, payload, None
    yield (
        "routine",
        Story,
        SYSTEM + "Make two ordered routine pages using the given words in order.",
        {"plan": {"words": ["نغسل", "ننشف"]}},
        None,
    )
    yield (
        "report",
        Focus,
        "Select the recorded event type as focus and an available word as next_word.",
        {"counts": {"tile_tap": 3}, "words": ["عاوني"]},
        None,
    )


def valid(node, value, data):
    if node == "text":
        return value.strip() == "عاوني"
    if node == "retrieval":
        return (
            len(value) == 1
            and value[0]["name"] == "search_pictograms"
            and value[0]["args"]["query"].casefold() == "help"
        )
    if node == "report":
        return value.focus == "tile_tap" and value.next_word == "عاوني"
    if node == "routine":
        return [p.word for p in value.pages] == data["plan"]["words"]
    item = value.model_dump()
    state = {
        **data,
        "context": {"get_existing_vocabulary": [{"label": w} for w in data["available"]]},
    }
    if node == "planner":
        state["plan"] = item
        if not {"story", "exercise"} <= set(value.tasks) or "عاوني" not in value.words:
            return False
    elif node == "vocabulary":
        state["words"] = item["items"]
    else:
        state[node] = item
    if node == "story" and not all(re.search("[ء-ي]", p.narration) for p in value.pages):
        return False
    return not validate(state, node)


async def probe(name):
    capabilities = set()
    routes = set()
    headers = {}

    async def capture(response):
        headers.update(response.headers)

    async with httpx.AsyncClient(trust_env=False, event_hooks={"response": [capture]}) as http:
        llm = gateway.chat(name, http)
        for node, schema, instruction, data, tools in probes():
            headers.clear()
            try:
                chain = factory.bind(llm, schema, tools)
                async with asyncio.timeout(settings.LLM_TIMEOUT):
                    msg = await chain.ainvoke(
                        [("system", instruction), ("human", json.dumps(data, ensure_ascii=False))]
                    )
                route = headers.get("x-routed-via", "")
                if "/" not in route or route.lower().startswith("groq/"):
                    print(name, "rejected route", flush=True)
                    return None
                routes.add(route)
                if len(routes) > 1:
                    print(name, "multiple upstreams, cannot attribute all capabilities", flush=True)
                    return None
                passed = valid(node, factory.parse(msg, schema, tools), data)
                if passed:
                    capabilities.update(gateway.REQUIRED[node])
                print(name, node, route, "pass" if passed else "invalid", flush=True)
            except Exception as exc:  # noqa: BLE001 - omit provider response bodies
                status = getattr(exc, "status_code", None)
                print(name, node, type(exc).__name__, status, flush=True)
                if status in {401, 403, 404, 429, 502, 503, 504} or isinstance(exc, TimeoutError):
                    break
    if capabilities and routes:
        return gateway.Verified(routes=routes, capabilities=capabilities)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="*")
    args = parser.parse_args()
    ready = await gateway.discover()
    if not args.models:
        for name, row in ready.items():
            print(name, " ".join(row.get("supported_parameters", [])))
        return
    path = settings.FREELLMAPI_REGISTRY
    for name in args.models:
        if name not in ready or name.startswith(("auto", "fusion")):
            raise SystemExit("Select an explicit model from the ready catalog")
        result = await probe(name)
        registry = gateway.registry() if path.exists() else gateway.Registry(base_url=gateway.url())
        registry.models.pop(name, None)
        registry.profiles = {k: v for k, v in registry.profiles.items() if name not in v}
        if result:
            registry.models[name] = result
        temp = path.with_suffix(".tmp")
        temp.write_text(registry.model_dump_json(indent=2))
        temp.replace(path)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001 - avoid leaking client configuration
        raise SystemExit(f"Gateway probe failed ({type(exc).__name__})") from None
