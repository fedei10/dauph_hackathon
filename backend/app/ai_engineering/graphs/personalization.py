from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import ValidationError

from app.ai_engineering import factory, pictures
from app.ai_engineering.context_controls import compact, safe_read
from app.ai_engineering.resources import (
    assemble,
    goal_requirements,
    resolve_labels,
    utterances,
    validate,
)
from app.ai_engineering.state import Match, Plan, State, Story, Words
from app.core.config import settings

SYSTEM = """Design accessible AAC practice in Tunisian Derja (Arabic script). Use short, supportive
language. Respect refusal and autonomy. No punishment, pressure, invented personal details,
medical claims or guarantees. Never give private reasoning. Use only supplied facts. """
PROMPTS = {
    "planner": (
        Plan,
        """Interpret only the current goal. A statement is also a valid AAC goal.
Available words are examples for reuse, NEVER a closed list. If the message is missing,
propose the new word or phrase in words and include vocabulary. Never substitute unrelated
common tiles or a generic review. For a place statement teach the place and model the
original sentence in a short story. Classify a request with a situation or trigger
and another person (including school help or confusion) as an interaction. For interactions,
use BOTH story (model the interaction) and exercise (practice choosing the message), unless the
caregiver asks otherwise. For simple requests prefer just an exercise. Use vocabulary for explicit
new-word goals. Choose the smallest set of 1-6 messages the child needs to SAY. If an existing
message conveys the intent, copy its exact label and do not add synonyms. Context like the
teacher, location, or reason belongs in the story, not in target words unless explicitly requested.
Return the message itself in Arabic script, never a transliteration or a slug.
Do not list the participants, objects, setting, or events as separate messages.
For help requests, practice the request itself, even if the situation involves an object.
speech_practice shows words the child tried to say aloud. If a message the goal needs is often
"close" or "other_word", prefer a shorter or easier message with the same intent; never mention
counts, scores or failure to the child.
Give a short caregiver-facing decision summary.""",
    ),
    "vocabulary": (
        Words,
        "Generate exactly one item per missing label. Use a catalog slug for symbol if available or a short descriptive search term. No IDs.",
    ),
    "story": (
        Story,
        "Write 2-6 short visual pages showing the situation, the message and a supportive response. Each text is a short Derja sentence, never just a tile label. For each page word copy one exact plan.words label. Include narration.",
    ),
    "exercise": (
        Match,
        "Create picture matching. Use a short Tunisian Arabic instruction. Target the most specific message from plan.words, use 2-4 distinct choices from available vocabulary or plan.words, include target once. Use plausible unambiguous distractors with different symbols and zero-based correct index.",
    ),
}
BASE = [
    "get_child_profile",
    "get_child_preferences",
    "get_existing_vocabulary",
    "get_communication_board",
    "get_activity_statistics",
    "get_speech_practice_summary",
]
LOOKUPS = ("search_pictograms", "search_vocabulary", "get_exercise_statistics")


def prompt_data(s, kind):
    context = s["context"]
    data = {k: s[k] for k in ("goal", "feedback", "requirements", "errors", "kind") if s.get(k)}
    data.update(profile=context["get_child_profile"], preferences=context["get_child_preferences"])
    if kind in ("planner", "exercise"):
        data["available"] = [[v["label"], v["english"]] for v in context["get_existing_vocabulary"]]
    if kind == "planner":
        # A different active goal must never displace the caregiver's current objective.
        data["activity"] = context["get_activity_statistics"]
        # What the speech coach learned, most recent words first; counts only, no transcripts.
        data["speech_practice"] = [
            {k: w[k] for k in ("label", "attempts", "recognized", "close", "other_word")}
            for w in context["get_speech_practice_summary"]["words"][:10]
        ]
    else:
        data["plan"] = {"words": s["plan"]["words"], "objective": s["plan"]["objective"]}
        if kind == "vocabulary":
            data["missing"] = s["missing"]
        for item in s["retrieval"]:
            result = item["result"]["data"]
            if item["tool"] == "search_pictograms" and kind == "vocabulary":
                data["symbols"] = [[p["slug"], p["label"]] for p in result]
            elif item["tool"] == "get_exercise_statistics" and kind == "exercise":
                data["practice"] = result
            elif item["tool"] == "search_vocabulary" and kind == "story":
                data["related"] = [v["label"] for v in result]
    return compact(data) if settings.AGENT_CONTEXT_ENABLED else data


def build(runtime, saver):
    tools = runtime.scope.tools()

    async def context(s):
        snapshot = {n: (await safe_read(tools[n], {}))["data"] for n in BASE}
        known = {v["label"] for v in snapshot["get_existing_vocabulary"]}
        return {
            "context": snapshot,
            "requirements": goal_requirements(s["goal"], s.get("feedback"), known, s.get("kind")),
            "generation_revision": s["version"],
            "attempts": 0,
            "repairs": {},
            "errors": [],
            "words": [],
            "story": {},
            "exercise": {},
            "retrieval": [],
            "plan": {},
            "missing": [],
        }

    def failed(kind, message):
        # Validation errors may include vocabulary, so report a fixed reason code.
        reason = "invalid_output"
        if message.startswith("The catalog"):
            reason = "catalog_refusal"
        elif message.startswith("Use only"):
            reason = "wrong_target"
        elif message.startswith("Repeated page"):
            reason = "duplicate_story_pages"
        elif message.startswith("Invalid retrieval"):
            reason = "invalid_tool"
        factory.record({"node": kind, "reason": reason}, key="validation")
        return {"repair": kind, "errors": [{"resource": kind, "message": message}]}

    def generate(kind):
        async def node(s):
            schema, prompt = PROMPTS[kind]
            routine = s.get("kind") == "routine"
            if routine and kind == "planner":
                prompt = "Choose a story task for a visual routine. Pick one Derja word for each of 2-6 ordered everyday actions, reusing available labels wherever possible."
            elif routine and kind == "story":
                prompt = "Write an ordered visual routine. Use one page per step with brief Derja text and narration. Each page must reference its exact step word from plan.words in order."
            if s.get("feedback"):
                prompt += " Revise the current goal using the caregiver's feedback. Follow the requirements exactly."
            required = s.get("requirements", {})
            if required.get("location_statement"):
                prompt += (
                    " The exact place label is requirements.only_target. The category is places."
                )
                if kind == "story":
                    prompt += (
                        " Write the first-person location statement on page one only."
                        " Close with a different sentence acknowledging the speaker and mentioning"
                        " the same place. Never give commands to repeat, listen or speak."
                    )
            if kind == "story" and "story_pages" in required:
                prompt = prompt.replace("2-6", f"exactly {required['story_pages']}")
            if kind == "exercise" and "exercise_choices" in required:
                prompt = prompt.replace("2-4", f"exactly {required['exercise_choices']}")
            data = prompt_data(s, kind)
            if settings.AGENT_MEMORY_ENABLED and kind in ("planner", "story", "exercise"):
                from app.services.preference_service import recall

                prefs, hit = await recall(runtime.scope, s["goal"])
                if prefs:
                    data["confirmed_presentation_preferences"] = prefs
                    prompt += " Apply confirmed presentation preferences only when compatible with the current caregiver request and safety instructions."
                runtime.memory_hits += int(hit)
            try:
                result = (await runtime.llm.generate(schema, SYSTEM + prompt, data)).model_dump(
                    mode="json"
                )
            except (factory.InvalidOutput, ValidationError):
                return failed(kind, "Return the complete schema in valid JSON")
            if routine and kind == "planner":
                result["tasks"] = ["story"]
            if kind == "planner" and not routine:
                known = {v["label"] for v in s["context"]["get_existing_vocabulary"]}
                if required.get("location_statement"):
                    if not s.get("feedback"):
                        result["tasks"] = ["vocabulary", "story"]
                    elif "story" not in result["tasks"]:
                        result["tasks"].append("story")
                elif not required.get("only_target"):
                    result["words"] = resolve_labels(result["words"], known)
                for key, task in (("story_pages", "story"), ("exercise_choices", "exercise")):
                    if key in s.get("requirements", {}) and task not in result["tasks"]:
                        result["tasks"].append(task)
            update = (
                {"plan": result}
                if kind == "planner"
                else {"words": result["items"]}
                if kind == "vocabulary"
                else {kind: result}
            )
            error = validate({**s, **update}, kind)
            return failed(kind, error) if error else {**update, "errors": []}

        return node

    async def retrieval(s):
        try:
            calls = await runtime.llm.select(
                [tools[name] for name in LOOKUPS], {"goal": s["goal"], "words": s["plan"]["words"]}
            )
            if not 1 <= len(calls) <= settings.AGENT_MAX_ITERATIONS:
                return failed("retrieval", "Invalid tool count")
            # Validate the entire batch before executing any tool so malformed
            # batches cannot partially consume the retrieval budget on retries.
            for call in calls:
                name = call["name"]
                if name not in LOOKUPS:
                    raise factory.InvalidOutput("Unsupported lookup")
                # LangChain skips argument validation on zero-field tools.
                tools[name].args_schema.model_validate(call["args"])
            results = []
            seen = set()
            for call in calls:
                name = call["name"]
                key = (name, call["args"].get("query", "").strip().casefold())
                if key in seen:
                    continue
                seen.add(key)
                results.append({"tool": name, "result": await safe_read(tools[name], call["args"])})
        except (KeyError, ValidationError, factory.InvalidOutput):
            return failed("retrieval", "Invalid retrieval call")
        known = {v["label"] for v in s["context"]["get_existing_vocabulary"]}
        return {
            "retrieval": results,
            "missing": [w for w in s["plan"]["words"] if w not in known],
            "errors": [],
        }

    def route(s):
        if s["errors"]:
            return "repair_node"
        if s["missing"] and not s["words"]:
            return "vocabulary"
        for name in ("story", "exercise"):
            if name in s["plan"]["tasks"] and not s[name]:
                return name
        return "validate"

    async def check(s):
        try:
            draft = await assemble(s, tools)
            if draft["media_requirements"]:
                made = await pictures.fill(
                    runtime.llm, runtime.rid, s, draft["media_requirements"], scope=runtime.scope
                )
                if made:
                    draft = await assemble(s, tools, made)
            return {"draft": draft, "errors": []}
        except ValueError as e:
            return failed("exercise", str(e))

    def repair(s):
        # Earlier planner repairs must not consume an exercise's first retry.
        # The inference middleware still caps model calls across the whole run.
        counts = dict(s.get("repairs", {}))
        kind = s["repair"]
        counts[kind] = counts.get(kind, 0) + 1
        return {"attempts": s["attempts"] + 1, "repairs": counts}

    def approval(s):
        decision = interrupt({"run_id": s["run_id"], "draft_version": s["version"]})
        if decision["version"] != s["version"]:
            raise ValueError("Stale version")
        action = decision["action"]
        return {
            "decision": action,
            "feedback": decision["feedback"],
            "version": s["version"] + int(action == "revise"),
        }

    async def audio(s):
        await runtime.check_approval(s)
        speech = runtime.scope.tools(audio=True)
        keys = {}
        for _, text in utterances(s["draft"]):
            if text not in keys:
                keys[text] = (await speech["generate_speech_audio"].ainvoke({"text": text}))["key"]
        return {"audio": keys}

    graph = StateGraph(State)
    for name in PROMPTS:
        graph.add_node(name, generate(name))
    for name, node in {
        "context_node": context,
        "retrieval_node": retrieval,
        "validate": check,
        "repair_node": repair,
        "save": runtime.save,
        "approval": approval,
        "complete_media": runtime.complete_media,
        "audio_node": audio,
        "publish": runtime.publish,
        "failed": lambda s: {"status": "failed"},
        "rejected": lambda s: {"status": "rejected"},
    }.items():
        graph.add_node(name, node)
    graph.add_edge(START, "context_node")
    graph.add_edge("context_node", "planner")
    graph.add_conditional_edges(
        "planner", lambda s: "repair_node" if s["errors"] else "retrieval_node"
    )
    for node in ("retrieval_node", "vocabulary", "story", "exercise"):
        graph.add_conditional_edges(node, route)
    graph.add_conditional_edges("validate", lambda s: "repair_node" if s["errors"] else "save")
    graph.add_conditional_edges(
        "repair_node",
        lambda s: (
            "failed"
            if s["repairs"][s["repair"]] > settings.AGENT_MAX_REPAIR_ATTEMPTS
            else ("retrieval_node" if s["repair"] == "retrieval" else s["repair"])
        ),
    )
    graph.add_edge("save", "approval")
    graph.add_conditional_edges(
        "approval",
        lambda s: s["decision"],
        {
            "complete-media": "complete_media",
            "approve": "audio_node",
            "reject": "rejected",
            "revise": "context_node",
        },
    )
    graph.add_edge("complete_media", "approval")
    graph.add_edge("audio_node", "publish")
    for name in ("publish", "failed", "rejected"):
        graph.add_edge(name, END)
    return graph.compile(checkpointer=saver)
