"""Opt-in live Storage demo. Run separately on the disposable local test DB."""

import asyncio
import os
import socket
import sys
from contextlib import asynccontextmanager
from hashlib import sha256
from uuid import UUID

import httpx
from dotenv import dotenv_values

from app.models import Pictogram
from tests.conftest import auth
from tests.pictogram_demo import WORDS
from tests.test_personalization import API, decide, poll


@asynccontextmanager
async def server(root):
    config = dotenv_values(".env")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    code = """
import os,uvicorn
from pathlib import Path
from app.main import app
from app.ai_engineering import factory,pictures
from app.services import speech_service
from tests.pictogram_demo import Shapes,speech
model=Shapes()
factory.create=lambda:model
async def draw(prompt):
    with (Path(os.environ["MEDIA_ROOT"])/"draws").open("a") as log:
        log.write("draw\\n")
    return await model.draw(prompt)
pictures.draw=draw
speech_service.synthesize=speech
uvicorn.run(app,host="127.0.0.1",port=int(os.environ["DEMO_PORT"]),log_level="warning")
"""
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        code,
        env={
            **os.environ,
            "DEMO_PORT": str(port),
            "MEDIA_ROOT": str(root),
            "PICTOGRAM_STORAGE": "supabase",
            "IMAGE_GENERATION_ENABLED": "true",
            "SUPABASE_URL": config["SUPABASE_URL"],
            "SUPABASE_SECRET_KEY": config["SUPABASE_SECRET_KEY"],
        },
    )
    try:
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=45) as client:
            for _ in range(160):
                assert process.returncode is None
                try:
                    if (await client.get("/docs")).is_success:
                        print("FastAPI PID", process.pid, flush=True)
                        break
                except httpx.ConnectError:
                    pass
                await asyncio.sleep(0.25)
            else:
                raise TimeoutError("startup")
            yield client
    finally:
        if process.returncode is None:
            process.terminate()
        await process.wait()


async def test_live_pictograms(seeded, tmp_path, db):
    child = str(seeded["child_id"])

    async def start(client, kind="practice"):
        r = await client.post(
            API + "/agents/plan",
            json={"child_id": child, "goal": "نتعلّم الأشكال", "kind": kind},
            headers=auth(),
        )
        assert r.status_code == 202, r.text
        return API + "/agents/runs/" + r.json()["data"]["run_id"]

    async def get(client, path):
        r = await client.get(API + path, headers=auth())
        assert r.is_success, r.text
        return r.json()["data"]

    async with server(tmp_path) as client:
        preflight = await client.options(
            API + "/children/" + child + "/boards",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"
        initial = await get(client, f"/boards/{seeded['board_id']}/snapshot")
        url = await start(client)
        draft = await poll(client, url)
        assert draft["plan"]["media_requirements"] == WORDS[-1:], draft
        assert (await decide(client, url, "complete-media")).status_code == 202
        complete = await poll(client, url)
        assert (
            complete["draft_id"] == draft["draft_id"] and not complete["plan"]["media_requirements"]
        ), complete
        assert (await decide(client, url, v=2)).status_code == 202
        final = await poll(client, url)
        assert final["status"] == "completed", final
        words = final["plan"]["proposed_vocabulary"]
        board = f"/boards/{words[0]['board_id']}/snapshot"
        tiles = (await get(client, board))["tiles"]
        assert len(tiles) == 5
        assert (await get(client, f"/boards/{seeded['board_id']}/snapshot"))["tiles"] == initial[
            "tiles"
        ]
        print("Five approved words, unchanged starter positions", len(initial["tiles"]), flush=True)
    assert not list(tmp_path.rglob("*.png"))
    assert not list((tmp_path / ".pictogram-retry").glob("*"))
    async with server(tmp_path) as client:
        assert (await get(client, board))["tiles"] == tiles
        for w, t in zip(words, tiles, strict=True):
            assert (t["vocabulary_id"], t["pictogram"]["id"], t["position"]) == (
                w["id"],
                w["pictogram_id"],
                w["position"],
            )
            pic = await db.get(Pictogram, UUID(w["pictogram_id"]))
            assert pic.object_key and pic.review_status == "approved"
            image = await client.get(API + f"/pictograms/{pic.id}/image", headers=auth())
            assert sha256(image.content).hexdigest() == pic.manifest["sha256"]
        url = await start(client, "routine")
        reuse = await poll(client, url)
        assert [(x["id"], x["pictogram_id"]) for x in reuse["plan"]["reused_vocabulary"]] == [
            (x["id"], x["pictogram_id"]) for x in words
        ]
        assert (await decide(client, url)).status_code == 202
        assert (await poll(client, url))["status"] == "completed"
        assert len((tmp_path / "draws").read_text().splitlines()) == 5
        print("Restart: five UUID pairs and PNG hashes verified, zero additional draws", flush=True)
        if os.getenv("DEMO_BROWSER") == "1":
            p = await asyncio.create_subprocess_exec(
                "node",
                "tests/pictogram_browser.cjs",
                env={
                    "PATH": os.environ["PATH"],
                    "HOME": os.environ["HOME"],
                    "NODE_PATH": os.getenv("NODE_PATH", ""),
                    "DEMO_CHILD": child,
                    "DEMO_URL": str(client.base_url).rstrip("/") + API,
                    "DEMO_AUTH": auth()["Authorization"],
                },
            )
            assert await p.wait() == 0
