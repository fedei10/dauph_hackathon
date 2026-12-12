"""Opt-in provider checks using synthetic data only. Run from backend."""

import asyncio
import uuid
from typing import TypedDict

from groq import AsyncGroq, GroqError
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict

from app.ai_engineering.factory import FAST, PRIMARY, Inference, tracer
from app.core.config import settings


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    word: str


class Probe(TypedDict):
    goal: str
    word: str


@tool
async def lookup():
    """Get the synthetic starter word for asking for help."""
    return {"label": "عاوني"}


async def main():
    if settings.LLM_PROVIDER != "groq":
        raise SystemExit("Use LLM_PROVIDER=groq for this direct smoke test")
    rid = str(uuid.uuid4())
    print("synthetic run", rid)

    async def probe(state):
        llm = Inference()
        [item] = await llm.select([lookup], state)
        assert item["name"] == lookup.name
        word = await lookup.ainvoke(item["args"])
        result = await llm.generate(Output, "Copy the label exactly into word", word)
        assert result.word == word["label"]
        return {"word": result.word}

    graph = (
        StateGraph(Probe)
        .add_node("probe", probe)
        .add_edge(START, "probe")
        .add_edge("probe", END)
        .compile()
    )
    try:
        async with AsyncGroq(
            api_key=settings.GROQ_API_KEY.get_secret_value(), max_retries=0, timeout=10
        ) as client:
            ids = {m.id for m in (await client.models.list()).data}
            print("models", PRIMARY in ids, FAST in ids)
    except GroqError as e:
        print("model listing unavailable", type(e).__name__)
    callback = tracer(rid, synthetic=True)
    try:
        await graph.ainvoke(
            {"goal": "Ask for help"}, config={"callbacks": [callback] if callback else []}
        )
        print("Groq tool + strict output OK")
    except Exception as e:  # noqa: BLE001 - keep provider bodies out of the terminal
        print("Groq graph failed", type(e).__name__)
        raise SystemExit(1) from None
    finally:
        if callback:
            callback.flush()
            print("Opik flush requested")
            import opik

            matches = opik.Opik().search_traces(
                project_name=settings.OPIK_PROJECT_NAME,
                filter_string=f'thread_id = "{rid}"',
                wait_for_at_least=1,
                wait_for_timeout=30,
            )
            print("Opik API readback", len(matches))


if __name__ == "__main__":
    asyncio.run(main())
