"""Resolve every reference from the authorized snapshot or catalog, never a generated ID."""

import re

from app.ai_engineering.state import State
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.services.pictogram_service import verified_image


def ready(p):
    if not p or p.get("review_status") == "rejected":
        return False
    if p["source"] == "kelma-placeholder":
        return settings.APP_ENV != "production" and settings.ALLOW_DEMO_SYMBOLS and bool(p["glyph"])
    if p.get("object_key"):
        return bool(
            p["source"] in ("kelma-generated", "kelma-verified")
            and p["license"]
            and (p.get("manifest") or {}).get("sha256")
        )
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


def revision_requirements(feedback: str, known: set[str]) -> dict:
    """Enforce explicit counts and unambiguous catalog lists in revision feedback."""
    numbers = {
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "زوز": 2,
        "ثلاثة": 3,
        "ثلاث": 3,
        "أربع": 4,
        "أربعة": 4,
        "deux": 2,
        "trois": 3,
        "quatre": 4,
    }
    count = r"(?<!\w)و?(" + "|".join(numbers) + r"|\d+)\s+"
    requirements = {}
    # A named single target and the exercise distractors have different roles.
    target = re.search(
        r"(?:استعمل كان كلمة|استعمل فقط كلمة|use only(?: the word)?)\s+«?([\w]+)(?:»?)(?=\s|[.,،]|$)",
        feedback,
        re.IGNORECASE,
    )
    if target and target[1] in known:
        requirements["only_target"] = target[1]
    for key, noun, dual in (
        ("story_pages", r"(?:story\s+)?pages?|صفحات|صفحة", r"صفحتين|صفحتان"),
        (
            "exercise_choices",
            r"(?:exercise\s+)?(?:choices|options)|اختيارات|خيارات|choix",
            r"اختيارين|خيارين",
        ),
    ):
        match = re.search(count + "(?:" + noun + r")\b", feedback, re.IGNORECASE)
        if match:
            value = match[1].lower()
            requirements[key] = int(value) if value.isdecimal() else numbers[value]
        elif match := re.search(rf"\bو?(?:{dual})\b", feedback):
            requirements[key] = 2
        if key == "exercise_choices" and match:
            tail = re.split(r"[.!\n؟]", feedback[match.end() :], maxsplit=1)[0].strip(" :،")
            labels = re.split(r"\s*[,،]\s*|\s+(?:and\s+|et\s+|و\s*)", tail, flags=re.IGNORECASE)
            if len(labels) == requirements[key] and set(labels) <= known:
                requirements["choice_labels"] = labels
    return requirements


def goal_requirements(goal, feedback, known, kind):
    required = revision_requirements(feedback or "", known)
    if kind == "routine" or "only_target" in required:
        return required
    # A short, first-person location statement is itself the message to teach.
    # Keep the place even when it is missing from the child's catalog.
    match = re.fullmatch(
        r"(?:أنا|انا|آنا|إني|اني|راني|أنايا)\s+(?:في|فـ?)\s+([ء-ي]+(?:\s+[ء-ي]+){0,2})[.!؟]?",
        goal.strip(),
    )
    if match:
        place = match[1]
        if place not in known and place.removeprefix("ال") in known:
            place = place.removeprefix("ال")
        required.update(only_target=place, location_statement=True)
        required.setdefault("story_pages", 2)
    return required


def unrelated_draft(plan):
    """Catch refusals disguised as a schema-valid plan, including pending older drafts."""
    return bool(
        re.search(
            r"\b(?:cannot|can't|unable to|could not|not possible to)\s+(?:generate|create|provide|fulfill|support|satisfy)"
            r"|\bplease provide (?:a |another |a different )?goal\b"
            r"|(?:لا يمكنني|ما نجمش|ما ننجّمش)\s+(?:إنشاء|توليد|نحضّر|نوفر)",
            plan.get("decision_summary", ""),
            re.IGNORECASE,
        )
    )


def validate(s: State, kind):
    p = s["plan"]
    required = s.get("requirements", {})
    labels = p["words"]
    known = {v["label"] for v in s["context"]["get_existing_vocabulary"]}
    if kind == "planner":
        if unrelated_draft(p):
            return "The catalog is extensible. Propose the missing Derja word for the actual message. Never substitute a fallback exercise."
        if "only_target" in required and labels != [required["only_target"]]:
            return f"Use only {required['only_target']} in plan.words. Distractors are for choices only."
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
        if len(pages) != required.get("story_pages", len(pages)):
            return f"Caregiver requires exactly {required['story_pages']} story pages"
        if len({r["text"] for r in pages}) != len(pages):
            return "Repeated page text. Give each page a different sentence, alternating speaker and response."
        if len(story["title"]) > 200 or not 2 <= len(pages) <= 6:
            return "Use short title and 2-6 distinct pages"
        if required.get("location_statement") and not any(
            required["only_target"] in r["text"] for r in pages
        ):
            return "Include the requested place in a first-person sentence on a story page"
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
        if len(choices) != required.get("exercise_choices", len(choices)):
            return f"Caregiver requires exactly {required['exercise_choices']} exercise choices"
        if "choice_labels" in required and set(choices) != set(required["choice_labels"]):
            return f"Use exactly these caregiver-requested choices: {required['choice_labels']}"
        index = e["correct_choice_index"]
        allowed = known.union(labels)
        # Specific messages: the repair prompt only sees this text, so it must name what to change.
        if e["target"] not in labels:
            return f"target must be exactly one of plan.words: {labels}"
        if not 2 <= len(choices) <= 4 or len(set(choices)) != len(choices):
            return "Use 2-4 distinct choices"
        if unknown := [c for c in choices if c not in allowed]:
            return f"Not available: {unknown}. Every choice must be an exact label from available or plan.words"
        if not 0 <= index < len(choices) or choices[index] != e["target"]:
            return "correct_choice_index must be the zero-based position of target in choices"


async def assemble(s: State, tools, extra=None):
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
        if not ready(pic) and label in (extra or {}):
            pic = extra[label]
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
        raise ConflictError("Unresolved symbols. Complete missing pictograms first.")
