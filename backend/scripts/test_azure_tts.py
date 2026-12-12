"""Run with python -m scripts.test_azure_tts from backend/."""

import asyncio

PHRASES = {
    "water": "أنا نحب نشرب ماء",
    "help": "عاوني يعيشك",
    "confusion": "ما فهمتش",
    "home": "نحب نمشي للدار",
    "play": "نحب نلعب بالكورة",
    "refusal": "ما نحبش",
    "rest": "نحب نرتاح شوية",
    "pain": "توجعني كرشي",
}


async def main():
    from app.services.speech_service import path_for, synthesize, voices

    for voice in voices():
        for name, phrase in PHRASES.items():
            key = await synthesize(phrase, voice)
            print(name, voice, path_for(key).stat().st_size)


if __name__ == "__main__":
    asyncio.run(main())
