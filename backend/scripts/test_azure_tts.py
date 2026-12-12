
import asyncio
import os
from pathlib import Path
from xml.sax.saxutils import escape

import httpx


KEY = os.environ["AZURE_SPEECH_KEY"]
REGION = os.environ["AZURE_SPEECH_REGION"]

ENDPOINT = (
    f"https://{REGION}.tts.speech.microsoft.com"
    "/cognitiveservices/v1"
)

VOICES = [
    "ar-TN-ReemNeural",
    "ar-TN-HediNeural",
]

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


async def synthesize(client, text, voice):
    ssml = f"""
    <speak version="1.0"
           xmlns="http://www.w3.org/2001/10/synthesis"
           xml:lang="ar-TN">
        <voice name="{voice}">
            {escape(text)}
        </voice>
    </speak>
    """

    response = await client.post(
        ENDPOINT,
        headers={
            "Ocp-Apim-Subscription-Key": KEY,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat":
                "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "Kelma",
        },
        content=ssml.encode("utf-8"),
    )

    response.raise_for_status()
    return response.content


async def main():
    async with httpx.AsyncClient(timeout=30) as client:
        for voice in VOICES:
            directory = Path("media/speech_tests") / voice
            directory.mkdir(parents=True, exist_ok=True)

            for name, phrase in PHRASES.items():
                audio = await synthesize(
                    client, phrase, voice
                )

                path = directory / f"{name}.mp3"
                path.write_bytes(audio)

                print(f"Generated: {path}")


if __name__ == "__main__":
    asyncio.run(main())
