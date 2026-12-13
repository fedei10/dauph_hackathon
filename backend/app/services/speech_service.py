"""Azure Speech REST. Only the service resolves opaque cache keys to disk."""

import asyncio
import json
import os
import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape, quoteattr

import httpx

from app.core.config import settings
from app.core.exceptions import AppError, NotFoundError, UnprocessableError


class SpeechError(AppError):
    status_code = 503
    default_message = "Speech synthesis unavailable"


def voices():
    return [settings.TTS_VOICE, settings.TTS_ALTERNATIVE_VOICE]


def cache_key(text, voice=None):
    voice = voice or settings.TTS_VOICE
    if voice not in voices() or not text.strip() or len(text) > 2000:
        raise UnprocessableError("Unsupported voice or text")
    config = ["azure", settings.TTS_LANGUAGE, voice, settings.TTS_OUTPUT_FORMAT, "v2", text]
    return sha256(json.dumps(config, ensure_ascii=False).encode()).hexdigest()


def path_for(key):
    if not re.fullmatch("[0-9a-f]{64}", key):
        raise NotFoundError()
    return settings.MEDIA_ROOT / "private" / (key + ".mp3")


def write(path: Path, audio: bytes):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(audio)
            f.flush()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


async def synthesize(text: str, voice: str | None = None, *, metrics=None) -> str:
    voice = voice or settings.TTS_VOICE
    key = cache_key(text, voice)
    path = path_for(key)
    info = metrics if metrics is not None else {}
    info.update(voice=voice, characters=len(text), cache_hit=False)
    if settings.TTS_CACHE_ENABLED and path.is_file() and path.stat().st_size:
        info.update(cache_hit=True, size=path.stat().st_size)
        return key
    if not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION:
        raise SpeechError()
    ssml = (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis"'
        f' xmlns:mstts="http://www.w3.org/2001/mstts" xml:lang="{settings.TTS_LANGUAGE}">'
        # Words are played one after the other: keep the silence around each one very short.
        f'<voice name={quoteattr(voice)}><mstts:silence type="Leading-exact" value="0ms"/>'
        f'<mstts:silence type="Tailing-exact" value="30ms"/>{escape(text)}</voice></speak>'
    )
    url = f"https://{settings.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    headers = {
        "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY.get_secret_value(),
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": settings.TTS_OUTPUT_FORMAT,
        "User-Agent": "Kelma",
    }
    async with httpx.AsyncClient(timeout=settings.TTS_TIMEOUT) as client:
        for attempt in range(3):
            try:
                r = await client.post(url, headers=headers, content=ssml.encode())
                info["http_status"] = r.status_code
                if r.status_code == 200 and r.content.startswith((b"ID3", b"\xff")):
                    await asyncio.to_thread(write, path, r.content)
                    info["size"] = len(r.content)
                    return key
                if r.status_code < 500 and r.status_code != 429:
                    break
            except httpx.TransportError as e:
                info["error"] = type(e).__name__
            if attempt < 2:
                await asyncio.sleep(0.25 * 2**attempt)
    raise SpeechError()
