"""Loopback-only E2E entry point. No synthetic credentials in production routes."""

import asyncio
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

if os.environ.get("TEST_POSTGRES_DB") != "fahm_quality_test" or not os.getenv("TEST_POSTGRES_PORT"):
    raise RuntimeError("Start with the disposable quality runner")

os.environ.update(CORS_ORIGINS='["http://127.0.0.1:3310"]', CLOUDFLARE_API_TOKEN="")
from tests.conftest import CAREGIVER, SessionLocal, app, engine, make_token, run_alembic, seed

# conftest must initialize the disposable database and signing key before any app import.
if engine.url.database != "fahm_quality_test":
    raise RuntimeError("Invalid browser test database")

from app.ai_engineering import factory
from app.core.config import settings
from app.core.telemetry import configure_otel
from app.services import speech_practice_service as practice
from app.services import speech_service as speech
from tests.test_personalization import FakeModel


async def prepare():
    async with SessionLocal() as db:
        await seed(db, CAREGIVER)
    await engine.dispose()


async def recognize(wav, rate):
    assert rate == 16000 and wav.startswith(b"RIFF")
    return ["بيب", "بيب."]


async def judge(target, alternatives, quality):
    return "not_heard"


async def synthesize(text, voice=None, **kwargs):
    key = speech.cache_key(text, voice)
    speech.write(speech.path_for(key), tone)
    return key


async def synthetic(scope, receive, send):
    # Only the non-secret fixture marker reaches browser traces. FastAPI still
    # verifies the ephemeral RSA signature, authorized party and child permissions.
    if scope["type"] == "http":
        scope["headers"] = [
            (k, ("Bearer " + make_token(CAREGIVER)).encode())
            if k == b"authorization" and v == b"Bearer synthetic-caregiver"
            else (k, v)
            for k, v in scope["headers"]
        ]
    await app(scope, receive, send)


if __name__ == "__main__":
    with TemporaryDirectory() as media:
        if os.getenv("FAHM_QA_TRACE") == "1":
            settings.OTEL_ENABLED = True
            settings.OTEL_EXPORTER_OTLP_ENDPOINT = "http://127.0.0.1:4318"
            configure_otel(app)
        settings.MEDIA_ROOT = Path(media)
        settings.ALLOW_DEMO_SYMBOLS = True
        settings.TTS_CACHE_ENABLED = True
        factory.Groq = FakeModel
        practice.recognize = recognize
        practice.judge = judge
        speech.synthesize = synthesize
        tone = subprocess.check_output(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=510:duration=0.25",
                "-f",
                "mp3",
                "pipe:1",
            ]
        )
        run_alembic("upgrade", "head")
        asyncio.run(prepare())
        uvicorn.run(synthetic, host="127.0.0.1", port=8310, access_log=False, lifespan="on")
