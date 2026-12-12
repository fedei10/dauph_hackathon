"""Read-only supports. No model-generated numbers, autonomous settings changes or speech."""

from pydantic import ValidationError

from app.ai_engineering import factory
from app.ai_engineering.context import Scope
from app.ai_engineering.state import Output
from app.repositories.agent_repository import AgentRepository
from app.schemas.common import PageParams
from app.services import board_service


class Focus(Output):
    focus: str
    next_word: str


async def report(user, cid):
    scope = Scope(cid, user.id)
    tools = scope.tools()
    counts = {
        row["event_type"]: row["count"]
        for row in (await tools["get_activity_statistics"].ainvoke({}))["data"]
    }
    words = [w["label"] for w in (await tools["get_existing_vocabulary"].ainvoke({}))["data"]]
    focus = word = None
    if counts and words:
        try:
            result = await factory.create().generate(
                Focus,
                "Select a recorded event_type to describe and one exact existing word for a proposed practice goal. Never infer progress or diagnosis.",
                {"counts": counts, "words": words},
            )
            focus = result.focus
            word = result.next_word
        except (factory.ProviderError, factory.InvalidOutput, ValidationError):
            pass
    summary = f"{sum(counts.values())} recorded communication events."
    if focus in counts:
        summary += f" {counts[focus]} events of type {focus}."
    return {
        "counts": counts,
        "summary": summary,
        "next_goal": f"Offer a chance to use «{word}»." if word in words else None,
    }


async def suggestions(db, user, cid, sentence, context):
    boards, _ = await board_service.list_boards(db, user, cid, PageParams(page_size=1))
    if not boards:
        return []
    _, tiles = await board_service.get_board(db, user, boards[0].id)
    stats = await AgentRepository(db).activity(cid, "get_vocabulary_usage")
    usage = {r["vocabulary_id"]: r["uses"] for r in stats}
    items = []
    for t in tiles:
        v = t.vocabulary
        label = t.label_override or v.text
        if t.is_hidden or v.deleted_at or label in sentence.split() or sentence.endswith(label):
            continue
        tags = {label.casefold(), (v.gloss_en or "").casefold(), v.category.value}
        if v.pictogram and not v.pictogram.deleted_at:
            tags.update(v.pictogram.keywords)
        relevant = bool(tags.intersection(context.casefold().split()))
        request = sentence.strip().endswith("نحب") and v.category.value in ("food", "actions")
        items.append(
            (
                (relevant, request, usage.get(v.id, 0), -t.position),
                {"label": label, "vocabulary_id": v.id},
            )
        )
    return [item for _, item in sorted(items, reverse=True)[:3]]


def adapt(history, bounds):
    completed = sum(r["ended_at"] is not None for r in history)
    hints = sum(n for r in history if type(n := r.get("hints")) is int and n > 0)
    choices = None
    if history and isinstance(bounds, dict):
        lo, hi = bounds.get("min_choices"), bounds.get("max_choices")
        if type(lo) is int and type(hi) is int and 2 <= lo <= hi <= 4:
            choices = lo if hints or completed < len(history) else hi
    return {
        "attempts": len(history),
        "completed": completed,
        "hints": hints,
        "proposed_choices": choices,
    }
