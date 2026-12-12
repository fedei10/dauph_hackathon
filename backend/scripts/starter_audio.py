import asyncio

from app.services.speech_service import synthesize
from scripts.seed_data import DERJA_STARTER_WORDS


async def main():
    for word, *_ in DERJA_STARTER_WORDS:
        await synthesize(word)
    print("24 starter words cached")


if __name__ == "__main__":
    asyncio.run(main())
