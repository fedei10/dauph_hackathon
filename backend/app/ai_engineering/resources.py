"""Resolve every reference from the authorized snapshot or catalog, never a generated ID."""

import re

from app.ai_engineering.state import State
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.services.pictogram_service import verified_image


def ready(p):
    if not p:
        return False
    if p["source"] == "kelma-placeholder":
        return settings.ALLOW_DEMO_SYMBOLS and bool(p["glyph"])
    return verified_image(p) is not None


def resolve_labels(labels, known):
    """Keep whole catalog phrases. Split other phrases only if all tokens exist."""
    result = []
    for label in labels:
        parts = label.split()
        result.extend(parts if label not in known and set(parts) <= known else [label])
    return list(dict.fromkeys(result))


def arabic_text(text):
    # Script check only. Dialect and meaning still require adult review.
    return bool(re.search("[ء-ي]", text)) and not re.search("[a-zA-Z]", text)


def validate(s: State, kind):
    p = s["plan"]
    labels = p["words"]
    known = {v["label"] for v in s["context"]["get_existing_vocabulary"]}
    if kind == "planner":
        if any(w not in known and not arabic_text(w) for w in labels):
            return "Use Arabic script for new Derja labels"
        if (
            not 1 <= len(labels) <= 6
            or len(set(labels)) != len(labels)
            or any(len(w) > 120 for w in labels)
        ):
            return "Choose one to six distinct short Derja labels"
        if not p["tasks"] or len(p["objective"]) > 200:
            return "Choose tasks and a short objective"
        if set(labels) <= known and not {"story", "exercise"}.intersection(p["tasks"]):
            return "Vocabulary already available. Choose story or exercise for practice"
    if kind == "vocabulary":
        words = s["words"]
        if sorted(w["label"] for w in words) != sorted(s["missing"]) or any(
            len(w["english"]) > 120 for w in words
        ):
            return "Provide exactly the missing labels and short English glosses"
    if kind == "story":
        story = s["story"]
        pages = story["pages"]
        if (
            len(story["title"]) > 200
            or not 2 <= len(pages) <= 6
            or len({r["text"] for r in pages}) != len(pages)
        ):
            return "Use short title and 2-6 distinct pages"
        if not all(r["word"] in labels for r in pages):
            return "Every page must reference a target word"
        if not all(arabic_text(p["text"]) and arabic_text(p["narration"]) for p in pages):
            return "Use Arabic script for page text and narration"
        if s.get("kind") != "routine" and all(p["text"] in labels for p in pages):
            return "Write a connected scene with short sentences instead of isolated labels"
    if kind == "exercise":
        e = s["exercise"]
        if not arabic_text(e["instruction"]):
            return "Write the matching instruction in Tunisian Arabic script"
        choices = e["choices"]
        index = e["correct_choice_index"]
        if not (
            2 <= len(choices) <= 4
            and len(set(choices)) == len(choices)
            and set(choices) <= known.union(labels)
            and e["target"] in labels
            and 0 <= index < len(choices)
            and choices[index] == e["target"]
        ):
            return "Use distinct available labels and one target at the zero-based correct index"


async def assemble(s: State, tools):
    plan = s["plan"]
    board = s["context"]["get_communication_board"]
    known = {v["label"]: v for v in s["context"]["get_existing_vocabulary"]}
    required = list(plan["words"])
    ex = s.get("exercise")
    if ex:
        required += [w for w in ex["choices"] if w not in required]
    proposals = []
    reused = []
    media = []
    refs = {}
    for label in required:
        existing = known.get(label)
        pic = None
        if existing and existing["pictogram_id"]:
            pic = (
                await tools["get_pictogram"].ainvoke({"pictogram_id": existing["pictogram_id"]})
            )["data"]
        if existing:
            item = {**existing, "spoken": label}
            reused.append(item)
        else:
            item = next(x.copy() for x in s["words"] if x["label"] == label)
            i = len(proposals)
            free = board["free"]
            overflow = i >= len(free)
            item.update(
                new_board=overflow,
                position=i - len(free) if overflow else free[i],
                board_id=None if overflow else board["board_id"],
            )
            proposals.append(item)
        if not ready(pic):
            term = label if existing else item["symbol"]
            candidates = (await tools["search_pictograms"].ainvoke({"query": term[:80]}))["data"]
            exact = [
                p
                for p in candidates
                if term.casefold()
                in {
                    p["label"].casefold(),
                    p["slug"].casefold(),
                    *(
                        str(v).casefold()
                        for k, v in (p.get("manifest") or {}).items()
                        if k.startswith("label_")
                    ),
                }
            ]
            pic = next((p for p in exact if ready(p)), pic or next(iter(exact), None))
        if not ready(pic):
            media.append(label)
        ref = {
            "label": label,
            "pictogram_id": pic["id"] if pic else None,
            "glyph": pic["glyph"] if pic else None,
            "image_path": pic["image_path"] if pic else None,
            "source": pic["source"] if pic else None,
        }
        item.update(ref, audio_required=True)
        refs[label] = ref
    stories = []
    exercises = []
    if s.get("story"):
        stories.append(
            {
                "title": s["story"]["title"],
                "kind": "routine" if s.get("kind") == "routine" else "story",
                "pages": [
                    {**page, **refs[page["word"]], "page_number": i}
                    for i, page in enumerate(s["story"]["pages"], 1)
                ],
            }
        )
    if ex:
        choices = [refs[w] for w in ex["choices"]]
        ids = [r["pictogram_id"] for r in choices if r["pictogram_id"]]
        if len(set(ids)) != len(ids):
            raise ValueError("Choose distractors with different symbols")
        exercises.append(
            {
                "exercise_type": "picture_matching",
                "instruction": ex["instruction"],
                "target_word": ex["target"],
                "choices": choices,
                "correct_choice_index": ex["correct_choice_index"],
                "hint_after_attempts": 1,
                "show_answer_after_attempts": 2,
            }
        )
    return {
        "objective": plan["objective"],
        "decision_summary": plan["decision_summary"],
        "reused_vocabulary": reused,
        "proposed_vocabulary": proposals,
        "stories": stories,
        "exercises": exercises,
        "media_requirements": media,
        "board_version": board.get("version"),
    }


def utterances(plan):
    for k in ("reused_vocabulary", "proposed_vocabulary"):
        for word in plan[k]:
            yield word, word["spoken"]
    for story in plan["stories"]:
        for page in story["pages"]:
            yield page, page["narration"]
    for exercise in plan["exercises"]:
        yield exercise, exercise["instruction"]


def require_media(plan):
    if plan["media_requirements"]:
        raise ConflictError("Unresolved symbols. Import verified media and request revision.")
