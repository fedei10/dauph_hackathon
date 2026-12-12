from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import ValidationError

from app.ai_engineering import factory
from app.ai_engineering.resources import assemble, resolve_labels, utterances, validate
from app.ai_engineering.state import Match, Plan, State, Story, Words
from app.core.config import settings

SYSTEM = """Design accessible AAC practice in Tunisian Derja (Arabic script). Use short, supportive
language. Respect refusal and autonomy. No punishment, pressure, invented personal details,
medical claims or guarantees. Never give private reasoning. Use only supplied facts. """
PROMPTS = {
    "planner": (
        Plan,
        """Interpret the objective. For situational requests involving another person and a trigger,
use BOTH story (model the interaction) and exercise (practice choosing the message), unless the
caregiver asks otherwise. For simple requests prefer just an exercise. Use vocabulary for explicit
new-word goals. Choose the smallest set of 1-6 messages the child needs to SAY. If an existing
message conveys the intent, copy its exact label and do not add synonyms. Context like the
teacher, location, or reason belongs in the story, not in target words unless explicitly requested.
Give a short caregiver-facing decision summary.""",
    ),
    "vocabulary": (
        Words,
        "Generate exactly one item per missing label. Use a catalog slug for symbol if available or a short descriptive search term. No IDs.",
    ),
    "story": (
        Story,
        "Write 2-6 distinct short visual pages. For each page word copy one exact plan.words label. Include narration.",
    ),
    "exercise": (
        Match,
        "Create picture matching. Copy a target from plan.words, use 2-4 distinct choices from available vocabulary or plan.words, include target once. Use plausible unambiguous distractors with different symbols and zero-based correct index.",
    ),
}
BASE = [
    "get_child_profile",
    "get_child_preferences",
    "get_active_goals",
    "get_existing_vocabulary",
    "get_communication_board",
    "get_activity_statistics",
]


def build(runtime, saver):
    tools = runtime.scope.tools()

    async def context(s):
        return {
            "context": {n: (await tools[n].ainvoke({}))["data"] for n in BASE},
            "attempts": 0,
            "errors": [],
            "words": [],
            "story": {},
            "exercise": {},
            "retrieval": [],
            "plan": {},
            "missing": [],
        }

    def failed(kind, message):
        return {"repair": kind, "errors": [{"resource": kind, "message": message}]}

    def generate(kind):
        async def node(s):
            schema, prompt = PROMPTS[kind]
            routine = s.get("kind") == "routine"
            if routine and kind == "planner":
                prompt = "Choose a story task for a visual routine. Pick one Derja word for each of 2-6 ordered everyday actions, reusing available labels wherever possible."
            elif routine and kind == "story":
                prompt = "Write an ordered visual routine. Use one page per step with brief Derja text and narration. Each page must reference its exact step word from plan.words in order."
            data = {k: s.get(k) for k in ("goal", "context", "feedback", "retrieval", "errors")}
            data["context"] = {
                **s["context"],
                "get_existing_vocabulary": [
                    [v["label"], v["english"]] for v in s["context"]["get_existing_vocabulary"]
                ],
            }
            if kind != "planner":
                data.update(plan=s["plan"], missing=s["missing"], proposals=s["words"])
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
                result["words"] = resolve_labels(result["words"], known)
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
                list(tools.values()), {"goal": s["goal"], "plan": s["plan"]}
            )
            if not 1 <= len(calls) <= settings.AGENT_MAX_ITERATIONS:
                return failed("retrieval", "Invalid tool count")
            # Validate the entire batch before executing any tool so malformed
            # batches cannot partially consume the retrieval budget on retries.
            for call in calls:
                name = call["name"]
                # LangChain skips argument validation on zero-field tools.
                tools[name].args_schema.model_validate(call["args"])
            results = []
            for call in calls:
                name = call["name"]
                results.append({"tool": name, "result": await tools[name].ainvoke(call["args"])})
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
            return {"draft": await assemble(s, tools), "errors": []}
        except ValueError as e:
            return failed("exercise", str(e))

    def repair(s):
        return {"attempts": s["attempts"] + 1}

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
            if s["attempts"] > settings.AGENT_MAX_REPAIR_ATTEMPTS
            else ("retrieval_node" if s["repair"] == "retrieval" else s["repair"])
        ),
    )
    graph.add_edge("save", "approval")
    graph.add_conditional_edges(
        "approval",
        lambda s: s["decision"],
        {"approve": "audio_node", "reject": "rejected", "revise": "context_node"},
    )
    graph.add_edge("audio_node", "publish")
    for name in ("publish", "failed", "rejected"):
        graph.add_edge(name, END)
    return graph.compile(checkpointer=saver)
