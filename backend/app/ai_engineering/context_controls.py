"""Adapters for the custom StateGraph. No second agent loop."""

from functools import lru_cache

from langchain.agents.middleware import PIIMiddleware
from langchain_core.messages import HumanMessage, trim_messages
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.runtime import Runtime
from sqlalchemy.exc import OperationalError


@lru_cache(maxsize=1)
def filters():
    return [
        PIIMiddleware(kind, strategy="redact") for kind in ("email", "credit_card", "ip", "url")
    ]


def redact(text):
    state = {"messages": [HumanMessage(content=text)]}
    for detector in filters():
        update = detector.before_model(state, Runtime(context=None))
        if update:
            state.update(update)
    return state["messages"][0].content


def compact(data):
    # Preserve feedback, the current task, exact choices and validation errors.
    data = {k: v for k, v in data.items() if v not in (None, {}, [], "")}
    goals = data.get("active_goals", [])
    if goals:
        recent = trim_messages(
            [HumanMessage(content=g["title"]) for g in goals],
            strategy="first",
            max_tokens=150,
            token_counter=count_tokens_approximately,
        )
        data["active_goals"] = [g.content for g in recent]
    if data.get("kind") == "practice":
        data.pop("kind")
    return data


async def safe_read(tool, args):
    return await tool.with_retry(
        retry_if_exception_type=(OperationalError,), stop_after_attempt=2
    ).ainvoke(args)
