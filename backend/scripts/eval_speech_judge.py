"""Evaluate the speech coach's decision (rules + caregiver variants + AI judge) on labelled cases.

    python -m scripts.eval_speech_judge                 # local run, prints metrics
    python -m scripts.eval_speech_judge --langsmith     # also a LangSmith experiment
    python -m scripts.eval_speech_judge --min 0.9       # exit 1 below 90 % accuracy

Run it after changing the judge prompt, the model (LLM_NODE_MODELS["speech"]) or the matching
rules. The cases are synthetic text — what Azure STT returned for adult and TTS speech — never
child data, so they may go to LangSmith. Caregiver confirmations measure the coach on real
attempts instead: GET /speech/practice/{child_id}/summary → coach_agreement.
"""

import argparse
import asyncio
from collections import Counter

DATASET = "kelma-speech-judge"
QUALITY = {"seconds": 1.5, "peak_db": -15.0}
# (target, what the recogniser returned, the right outcome)
CASES = [
    ("ماء", ["ماء", "ماء."], "recognized"),
    ("ماء", ["ما", "ما."], "recognized"),
    ("عاوني", ["أعودني", "أعودني."], "recognized"),  # real Azure output for Derja عاوني
    ("ناكل", ["نأكل", "نأكل."], "recognized"),  # MSA spelling
    ("خبز", ["خبزة", "خبزة."], "recognized"),  # Derja form
    ("ماما", ["mama", "Mama."], "recognized"),  # Latin-script transcript
    ("الطواليت", ["التواليت", "التواليت."], "recognized"),
    ("نلعب", ["نلعبو", "نلعبو."], "recognized"),
    ("لا", ["لا لا", "لا لا."], "recognized"),
    ("حليب", ["حليب ليه ولا تبعث هذا", "حليب؟ ليه؟"], "recognized"),  # word, then talking
    ("حليب", ["ح", "حا"], "close"),
    ("بابا", ["باء", "باء."], "close"),
    ("نحب ماء", ["ماء", "ماء."], "close"),  # half of a phrase
    ("حليب", ["مهبول", "مهبول."], "other_word"),
    ("حليب", ["خرتوش", "خرتوش."], "other_word"),
    ("نشرب", ["ناكل", "ناكل."], "other_word"),
    ("ماء", ["أمي", "أمي."], "other_word"),
    ("ماء", ["شكرا", "شكرا."], "other_word"),
    ("حليب", ["إحنا بالليل لحظة man", "إحنا بالليل لحظة. Man."], "uncertain"),
    ("ماء", ["aesthetic", "Aesthetic."], "other_word"),
    ("عاوني", ["شنوة هذا الصوت", "شنوة هذا الصوت؟"], "uncertain"),
    ("ماء", [], "no_speech"),
]


async def decide(target: str, heard: list[str]) -> dict:
    from app.services import speech_practice_service as practice

    outcome, judge = await practice.decide(target, heard, QUALITY)
    return {"outcome": outcome, "judge": judge}


def report(rows) -> float:
    ok = [r for r in rows if r["got"] == r["want"]]
    false_accept = [r for r in rows if r["got"] == "recognized" != r["want"]]
    false_reject = [r for r in rows if r["want"] == "recognized" != r["got"]]
    for r in rows:
        mark = "✓" if r["got"] == r["want"] else "✗"
        print(
            f"{mark} {r['target']:9} heard={r['heard'][:1]!s:28} want={r['want']:10} got={r['got']:10} ({r['judge']})"
        )
    accuracy = len(ok) / len(rows)
    print(f"\naccuracy {accuracy:.0%}  ({len(ok)}/{len(rows)})")
    print(f"false acceptances {len(false_accept)} (praised a miss) — keep at 0")
    print(f"false rejections  {len(false_reject)} (missed a real attempt)")
    print("decided by", dict(Counter(r["judge"] for r in rows)))
    return accuracy


def correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs["outcome"] == reference_outputs["outcome"]


def no_false_praise(outputs: dict, reference_outputs: dict) -> bool:
    return not (outputs["outcome"] == "recognized" != reference_outputs["outcome"])


def no_false_rejection(outputs: dict, reference_outputs: dict) -> bool:
    return not (reference_outputs["outcome"] == "recognized" != outputs["outcome"])


METRICS = [correct, no_false_praise, no_false_rejection]


async def langsmith_experiment():
    from langsmith import aevaluate

    from app.ai_engineering import tracing
    from app.ai_engineering.factory import configured_model

    client = tracing.client()  # the app's configured key, not the shell environment
    if not client.has_dataset(dataset_name=DATASET):
        # ponytail: created once; delete the dataset in LangSmith to reload edited CASES.
        dataset = client.create_dataset(DATASET, description="Kelma speech coach decisions")
        client.create_examples(
            dataset_id=dataset.id,
            inputs=[{"target": t, "heard": h} for t, h, _ in CASES],
            outputs=[{"outcome": o} for _, _, o in CASES],
        )

    async def target(inputs: dict) -> dict:
        return await decide(inputs["target"], inputs["heard"])

    await aevaluate(
        target,
        data=DATASET,
        evaluators=METRICS,
        experiment_prefix="speech-judge",
        metadata={"model": configured_model("speech")},
        max_concurrency=2,
        client=client,
    )


async def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--langsmith", action="store_true", help="also run a LangSmith experiment")
    p.add_argument("--min", type=float, default=0.85, help="minimum accuracy (exit 1 below)")
    a = p.parse_args()
    rows = []
    for t, h, want in CASES:
        got = await decide(t, h)
        rows.append(
            {"target": t, "heard": h, "want": want, "got": got["outcome"], "judge": got["judge"]}
        )
    accuracy = report(rows)
    if a.langsmith:
        await langsmith_experiment()
    false_accept = any(r["got"] == "recognized" != r["want"] for r in rows)
    raise SystemExit(1 if accuracy < a.min or false_accept else 0)


if __name__ == "__main__":
    asyncio.run(main())
