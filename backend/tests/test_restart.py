"""Resume an actual saved checkpoint in a new Python interpreter."""

import asyncio
import os
import sys
from uuid import UUID

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models import AgentRun
from app.services import speech_service
from tests.test_personalization import decide, plan, poll, resources
from tests.test_personalization import model as model_fixture  # noqa: F401


async def test_process_boundary(client, seeded, model):
    async with app.router.lifespan_context(app):
        url = await plan(client, seeded)
        draft = await poll(client, url)
        assert draft["status"] == "awaiting_approval"
    rid = UUID(draft["run_id"])
    reviewed = draft["plan"]
    phrases = [w["spoken"] for w in reviewed["reused_vocabulary"]]
    phrases.extend(p["narration"] for p in reviewed["stories"][0]["pages"])
    phrases.append(reviewed["exercises"][0]["instruction"])
    for phrase in phrases:
        await speech_service.synthesize(phrase)
    assert (await decide(client, url)).status_code == 202
    code = """
import asyncio,sys
from uuid import UUID
from app.services.agent_service import execute,checkpoints
from app.db.session import engine
async def main():
    assert engine.url.database.endswith('_test') and engine.url.host in ('localhost','127.0.0.1','::1')
    async with checkpoints() as saver:
        await execute(UUID(sys.argv[1]),saver)
    await engine.dispose()
asyncio.run(main())
"""
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        code,
        str(rid),
        env={
            **os.environ,
            "MEDIA_ROOT": str(settings.MEDIA_ROOT),
            "ALLOW_DEMO_SYMBOLS": "true",
            "TTS_CACHE_ENABLED": "true",
        },
    )
    assert await asyncio.wait_for(process.wait(), 45) == 0
    async with SessionLocal() as session:
        assert (await session.get(AgentRun, rid)).status == "completed"
    assert len(await resources(client, seeded, "stories")) == 1
