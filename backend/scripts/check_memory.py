"""Synthetic semantic retrieval smoke test. Downloads model weights only with --download."""

import argparse
import asyncio

from app.ai_engineering.preferences import LocalEmbeddings, rank
from app.core.config import settings

CASES = [
    ("المعلّمة ما فهمتش التمرين", "school"),
    ("نحب نشرب ماء", "meals"),
    ("عطشان نحب نشرب", "meals"),
    ("نحب نلعب مع صحابي", "play"),
    ("كرشي توجع فيا", "discomfort"),
    ("عاونّي نلبس صباطي", "dressing"),
    ("nheb nechreb mé", "meals"),
    ("Je veux jouer", "play"),
    ("Ask for water", "meals"),
    ("Request a break", None),
    ("hello", None),
]


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    if parser.parse_args().download:
        LocalEmbeddings(download=True)
    for goal, expected in CASES:
        match, _ = await rank(goal)
        selected = match["topic"] if match["score"] >= settings.MEMORY_MIN_SCORE else None
        print(goal, expected, selected, round(match["score"], 3), selected == expected)
    _, hit = await rank(CASES[0][0])
    print("repeated lookup cache hit", hit)


if __name__ == "__main__":
    asyncio.run(main())
