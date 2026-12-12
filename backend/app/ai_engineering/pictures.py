"""On-demand AAC pictograms: FLUX.1 schnell (Cloudflare Workers AI) via the Cloudflare Workers AI REST API.

Privacy: the image provider only receives a short English visual description written by the
LLM from the word and its gloss, plus a fixed style. Never the child profile or preferences.
Generated pictograms stay drafts (source kelma-generated) until a caregiver approves a plan
that uses them; publication then marks them kelma-verified so later workflows reuse them.
"""

import base64
import io
import json
import logging
import time
from hashlib import sha256

import httpx
from PIL import Image
from sqlalchemy import select, text

from app.ai_engineering import factory
from app.ai_engineering.context_controls import redact
from app.ai_engineering.state import Output
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Pictogram
from app.schemas.pictogram import PictogramRead
from app.services import pictogram_storage as storage

DRAFT = "kelma-generated"
STYLE = (
    # ponytail: FLUX ignores "no text"; a positive "wordless ... nothing else" keeps captions out
    "Wordless flat vector icon for a child's picture communication board: one centered subject "
    "filling most of the frame, flat bright colors, thick black outlines, plain white background, "
    "nothing else in the image. "
)
log = logging.getLogger(__name__)


class Visual(Output):
    label: str
    description: str


class Visuals(Output):
    items: list[Visual]


def clean(data: bytes) -> bytes:
    """Reject anything that is not a real, reasonably sized image; re-encode to strip metadata."""
    if not 0 < len(data) <= 5_000_000:
        raise ValueError("Image size out of bounds")
    with Image.open(io.BytesIO(data)) as im:
        im.verify()
    with Image.open(io.BytesIO(data)) as im:
        if (
            im.format not in {"PNG", "JPEG", "WEBP"}
            or min(im.size) < 128
            or im.width * im.height > 16_000_000
        ):
            raise ValueError("Unexpected image format")
        im = im.convert("RGB")
        im.thumbnail((512, 512))
        out = io.BytesIO()
        im.save(out, "PNG", optimize=True)
    return out.getvalue()


async def describe(llm, words: dict[str, str]) -> dict[str, str]:
    """One LLM call for all words (the run has a model-call budget). Falls back to the gloss."""
    try:
        reply = await llm.generate(
            Visuals,
            "For each AAC word, describe in at most 25 English words one concrete object or "
            "action to draw as a simple pictogram. No names, no text, no real people.",
            {"words": [{"label": k, "english": v} for k, v in words.items()]},
        )
        got = {v.label: v.description for v in reply.items}
    except Exception as e:  # noqa: BLE001 - the gloss is a usable description
        log.info("visual description failed (%s)", type(e).__name__)
        got = {}
    return {label: got.get(label) or gloss for label, gloss in words.items()}


async def draw(prompt: str) -> tuple[bytes, str, str]:
    """Cloudflare Workers AI direct: account id + API token from .env, never sent to the client."""
    if not settings.CLOUDFLARE_ACCOUNT_ID or not settings.CLOUDFLARE_API_TOKEN.get_secret_value():
        raise ValueError("Cloudflare credentials are not configured")
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.CLOUDFLARE_ACCOUNT_ID}/ai/run/{settings.IMAGE_MODEL}"
    )
    async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT, trust_env=False) as http:
        response = await http.post(
            url,
            headers={"Authorization": "Bearer " + settings.CLOUDFLARE_API_TOKEN.get_secret_value()},
            json={"prompt": prompt[:2000], "steps": 4},
        )
        response.raise_for_status()
        body = response.json()
    if not body.get("success") or not body.get("result", {}).get("image"):
        raise ValueError("Unexpected Cloudflare image response")
    return (
        base64.b64decode(body["result"]["image"], validate=True),
        "cloudflare",
        settings.IMAGE_MODEL,
    )


def generated(label, child, rid):
    return (
        select(Pictogram)
        .where(
            Pictogram.child_id == child,
            Pictogram.label == label,
            Pictogram.manifest["generated"].as_boolean().is_(True),
            Pictogram.deleted_at.is_(None),
            ((Pictogram.source == "kelma-verified") & (Pictogram.review_status == "approved"))
            | (
                (Pictogram.source == DRAFT)
                & (Pictogram.review_status == "pending")
                & (Pictogram.manifest["run_id"].astext == str(rid))
            ),
        )
        .order_by((Pictogram.source == DRAFT).asc(), Pictogram.created_at.desc())
        .limit(1)
    )


async def persist(scope, rid, revision, label, english, description):
    # Keep retry material until commit. The same normalized bytes, scope and label
    # produce the same object even after a timeout or rollback.
    identity = sha256(f"{scope.child}:{rid}:{revision}:{label}".encode()).hexdigest()
    stage = settings.MEDIA_ROOT / ".pictogram-retry" / (identity + ".json")
    async with SessionLocal.begin() as db:
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": int(identity[:15], 16)}
        )
        await scope.authorize(db)
        if p := await db.scalar(generated(label, scope.child, rid)):
            return p, "reused"
        prompt = redact(STYLE + description)
        if stage.is_file():
            retry = json.loads(stage.read_bytes())
            png = base64.b64decode(retry["png"], validate=True)
            if sha256(png).hexdigest() != retry["sha256"]:
                raise ValueError("Staged image checksum mismatch")
            description = retry["description"]
            prompt = retry["prompt"]
        else:
            raw, _, _ = await draw(prompt)
            png = clean(raw)
            stage.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            temp = stage.with_suffix(".tmp")
            temp.write_text(
                json.dumps(
                    {
                        "png": base64.b64encode(png).decode(),
                        "sha256": sha256(png).hexdigest(),
                        "prompt": prompt,
                        "description": description,
                    }
                )
            )
            temp.replace(stage)
        digest = sha256(png).hexdigest()
        path = f"pictograms/generated/{digest}.png"
        key = None
        if settings.PICTOGRAM_STORAGE == "supabase":
            key = f"generated/{identity}/{digest}.png"
            async with storage.client() as http:
                await storage.upload(http, key, png, "image/png")
        else:
            target = settings.MEDIA_ROOT / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(png)
        p = Pictogram(
            child_id=scope.child,
            review_status="pending",
            object_key=key,
            slug=f"gen-{identity}",
            label=label,
            language="aeb",
            image_path=path,
            alt_text=description[:255],
            keywords=list(dict.fromkeys([label[:64], english[:64]])),
            source=DRAFT,
            license="Generated with FLUX.1 schnell (Cloudflare Workers AI); pending caregiver review",
            manifest={
                "generated": True,
                "sha256": digest,
                "prompt": prompt,
                "model": settings.IMAGE_MODEL,
                "provider": "cloudflare",
                "run_id": str(rid),
                "revision": revision,
                "label_aeb": label,
                "label_en": english,
            },
        )
        db.add(p)
        await db.flush()
    try:
        stage.unlink(missing_ok=True)
    except OSError:
        log.warning("Could not remove committed pictogram retry file")
    return p, "generated"


def generation_blocker():
    if not settings.IMAGE_GENERATION_ENABLED:
        return "disabled"
    if settings.IMAGE_LIMIT == 0:
        return "zero_limit"
    return None


async def fill(llm, rid, s, labels, *, scope):
    gloss = {v["label"]: v.get("english") for v in s["context"]["get_existing_vocabulary"]}
    gloss.update({w["label"]: w["english"] for w in s.get("words") or []})
    found, events = {}, []
    async with SessionLocal() as db:
        await scope.authorize(db)
        for label in dict.fromkeys(labels):
            if p := await db.scalar(generated(label, scope.child, rid)):
                found[label] = PictogramRead.model_validate(p).model_dump(mode="json")
                events.append({"label": label, "outcome": "reused", "approved": p.source != DRAFT})
    budget = 0 if generation_blocker() else settings.IMAGE_LIMIT
    todo = [label for label in dict.fromkeys(labels) if label not in found]
    events += [{"label": label, "outcome": "limit"} for label in todo[budget:]]
    todo = todo[:budget]
    if todo:
        prompts = await describe(llm, {label: gloss.get(label) or label for label in todo})
        for label in todo:
            start = time.monotonic()
            event = {"label": label, "outcome": "failed"}
            try:
                p, outcome = await persist(
                    scope,
                    rid,
                    s.get("generation_revision", 1),
                    label,
                    gloss.get(label) or label,
                    prompts[label],
                )
                found[label] = PictogramRead.model_validate(p).model_dump(mode="json")
                event.update(
                    outcome=outcome, provider=p.manifest["provider"], model=p.manifest["model"]
                )
            except Exception as e:  # noqa: BLE001 - retain the rest of the draft
                event["error"] = type(e).__name__
                if isinstance(e, httpx.HTTPStatusError):
                    event["status"] = e.response.status_code
                log.warning(
                    "Pictogram generation failed run=%s error=%s status=%s",
                    rid,
                    event["error"],
                    event.get("status"),
                )
            event["seconds"] = round(time.monotonic() - start, 2)
            events.append(event)
    if events:
        factory.record({"node": "pictures", "images": events}, key="images")
    return found
