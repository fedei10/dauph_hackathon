"""Speech practice coach: plan targets, check one recording, suggest what comes next.

Azure STT (ar-TN) + target-word matching + audio-quality checks, then an LLM judge when the
exact match is unsure (dialect spellings, one misheard sound). Azure's dedicated
pronunciation assessment does not support ar-TN, and ASR is unreliable on children with
speech difficulties, so the outcome is "heard" / "close" / "another word" / "not sure" — never a
pronunciation score. Any browser recording (WebM/Opus, Ogg, MP4/AAC, WAV) is converted by
ffmpeg to 16 kHz mono PCM. Recordings live only in a temp file for the conversion and are
never stored; transcripts go to
the configured LLM only for an unsure attempt. The recogniser's top guess is stored with the
attempt so a caregiver can confirm it; it is never logged or shown to the child."""

import asyncio
import io
import logging
import math
import re
import sys
import tempfile
import unicodedata
import wave
from array import array
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from typing import Literal
from uuid import UUID, uuid4

import httpx
from langsmith.run_trees import RunTree
from pydantic import ValidationError
from sqlalchemy import select

from app.ai_engineering import factory, tracing
from app.ai_engineering.state import Output
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.models import CommunicationBoard, CommunicationEvent, LearningPlan
from app.models.event import CommunicationEventType
from app.models.goal import ReviewStatus
from app.repositories.board_repository import TileRepository
from app.repositories.event_repository import EventRepository
from app.services.authorization import READ_ROLES, RECORD_EVENT_ROLES, require_child_role
from app.services.board_service import to_snapshot
from app.services.speech_service import SpeechError

log = logging.getLogger(__name__)

MAX_BYTES = 1_000_000  # compressed upload; the page stops recording at 5 s
MAX_SECONDS = 30
RATE = 16000
FFMPEG_TIMEOUT = 15
# Demuxers for what browsers record (Chrome WebM, Firefox Ogg, Safari MP4) plus WAV/MP3, and
# only the local temp file may be opened: a crafted playlist cannot pull in files or URLs.
FFMPEG_INPUT = ["-protocol_whitelist", "file", "-format_whitelist", "wav,matroska,ogg,mov,mp3"]
MIN_SECONDS = 0.3
MIN_PEAK_DB = -40.0  # loudest 50 ms window; normal speech peaks around -20..-10 dBFS
PLAN_SIZE = 24
# Spaced repetition (Leitner boxes): a word recognized n times in a row comes back after
# BOX_DAYS[n] days; any miss sends it back to box 0. Quality failures say nothing about the word.
BOX_DAYS = (0, 1, 2, 4, 8)
TECHNICAL = {"too_quiet", "too_short", "no_speech"}
MISSES = {"close": "close", "other_word": "other_word", "uncertain": "unclear"}
REVIEW_DAYS = 14
ATTEMPT, REVIEW = CommunicationEventType.SPEECH_ATTEMPT, CommunicationEventType.SPEECH_REVIEW

_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_FOLD = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي", "ة": "ه", "ء": None}
)
_NOT_WORD = re.compile(r"[^\w\s]")


def normalize(text: str | None) -> str:
    """Arabic spelling variants ASR mixes up: hamza forms, ta marbuta, alef maqsura, harakat."""
    text = _DIACRITICS.sub("", unicodedata.normalize("NFKC", text or "").casefold())
    return " ".join(_NOT_WORD.sub(" ", text.translate(_FOLD)).split())


def _close(want: str, got: str) -> bool:
    # ponytail: exact after folding, one-letter slack only for words of 4+ letters.
    # Loosening this turns "not sure" into false praise; tune with real recordings.
    return want == got or (len(want) >= 4 and SequenceMatcher(None, want, got).ratio() >= 0.8)


def one_other_word(alternatives: list[str]) -> bool:
    """The recogniser's top two alternatives agree on one clear word (not mumbling, not a
    sentence). Used only after the target was not heard, to say "that's another word"."""
    top = {normalize(a) for a in alternatives[:2]}
    return len(top) == 1 and len((word := top.pop()).split()) == 1 and len(word) >= 2


def heard(target: str, alternatives: list[str]) -> bool:
    """True when the target's words appear, in order, in any recognition alternative."""
    want = normalize(target).split()
    if not want:
        return False
    for alt in alternatives:
        got = normalize(alt).split()
        for i in range(len(got) - len(want) + 1):
            if all(_close(w, g) for w, g in zip(want, got[i : i + len(want)], strict=True)):
                return True
    return False


async def to_wav(audio: bytes) -> bytes:
    """Any supported recording → 16 kHz mono 16-bit WAV via ffmpeg. An 80 Hz high-pass drops
    handling noise and rumble; loudness is left alone so the too-quiet check stays honest."""
    with tempfile.NamedTemporaryFile(suffix=".audio") as src:
        src.write(audio)
        src.flush()
        try:
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *FFMPEG_INPUT,
                "-i", src.name, "-vn", "-ac", "1", "-ar", str(RATE), "-af", "highpass=f=80",
                "-t", str(MAX_SECONDS), "-f", "s16le", "pipe:1",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )  # fmt: skip
        except FileNotFoundError as e:
            raise SpeechError("Audio conversion unavailable (ffmpeg not installed)") from e
        try:
            pcm, err = await asyncio.wait_for(proc.communicate(), FFMPEG_TIMEOUT)
        except TimeoutError:
            proc.kill()
            await proc.wait()
            raise UnprocessableError("Could not read the recording") from None
    if proc.returncode:
        log.warning("ffmpeg rejected a recording: %s", err.decode(errors="replace")[-200:].strip())
        raise UnprocessableError("Could not read the recording")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def quality(wav: bytes) -> tuple[dict, int]:
    """Duration, loudest 50 ms window (dBFS) and clipped-sample share of a 16-bit mono WAV."""
    try:
        with wave.open(io.BytesIO(wav)) as w:
            if w.getsampwidth() != 2 or w.getnchannels() != 1:
                raise UnprocessableError("Send 16-bit mono WAV")
            rate = w.getframerate()
            samples = array("h", w.readframes(w.getnframes()))
    except (wave.Error, EOFError) as e:
        raise UnprocessableError("Send 16-bit mono WAV") from e
    if sys.byteorder == "big":
        samples.byteswap()
    n, frame = len(samples), max(1, rate // 20)
    peak = max(
        (
            math.sqrt(sum(s * s for s in samples[i : i + frame]) / len(samples[i : i + frame]))
            for i in range(0, n, frame)
        ),
        default=0.0,
    )
    return {
        "seconds": round(n / rate, 2) if rate else 0.0,
        "peak_db": round(20 * math.log10(peak / 32768), 1) if peak else -120.0,
        "clipped": round(sum(1 for s in samples if abs(s) >= 32700) / n, 3) if n else 0.0,
    }, rate


async def recognize(wav: bytes, rate: int) -> list[str]:
    """Azure short-audio STT for ar-TN. Returns the recognition alternatives, [] on silence."""
    if not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION:
        raise SpeechError("Speech recognition unavailable")
    url = (
        f"https://{settings.AZURE_SPEECH_REGION}.stt.speech.microsoft.com"
        "/speech/recognition/conversation/cognitiveservices/v1"
    )
    try:
        async with httpx.AsyncClient(timeout=settings.TTS_TIMEOUT) as client:
            r = await client.post(
                url,
                params={
                    "language": settings.TTS_LANGUAGE,
                    "format": "detailed",
                    "profanity": "raw",
                },
                content=wav,
                headers={
                    "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY.get_secret_value(),
                    "Content-Type": f"audio/wav; codecs=audio/pcm; samplerate={rate}",
                },
            )
            r.raise_for_status()
    except httpx.HTTPError as e:
        log.warning("Azure speech recognition failed (%s)", type(e).__name__)
        raise SpeechError("Speech recognition unavailable") from e
    data = r.json()
    if data.get("RecognitionStatus") != "Success":
        return []
    return [t for n in data.get("NBest", []) for t in (n.get("Lexical"), n.get("Display")) if t]


class Judgement(Output):
    verdict: Literal["heard", "close", "not_heard"]


JUDGE_PROMPT = (
    "You judge one speech-practice attempt by a child with communication difficulties who "
    "speaks Tunisian Arabic (Derja). You only get the target word and what a speech "
    "recogniser trained mostly on other Arabic thought it heard. It often writes Derja in "
    "Modern Standard spelling or mishears one sound (for example أعودني for عاوني). "
    "verdict 'heard': an alternative is plausibly the target said by a child, allowing "
    "dialect spelling and one misheard sound. 'close': part of the target is clearly there "
    "(first syllable, or the right word with extra sounds). 'not_heard': a different word "
    "or nothing related. When unsure between two verdicts, pick the less generous one. "
    "Never score pronunciation and never diagnose."
)


async def judge(target: str, alternatives: list[str], q: dict) -> str:
    """Speech Analysis Worker's AI judge, used only when the exact match is unsure.
    It sees the target and the recogniser's alternatives (never audio, never the child's
    identity); LangSmith receives only the verdict."""
    run = _langsmith_run()
    verdict, error = None, "judge_failed"
    try:
        result = await factory.create().generate(
            Judgement,
            JUDGE_PROMPT,
            {
                "target": target,
                "heard": list(dict.fromkeys(alternatives))[:6],
                "audio": {"seconds": q["seconds"], "loudness_dbfs": q["peak_db"]},
            },
        )
        verdict = result.verdict
        return verdict
    except Exception as e:
        error = f"judge_failed: {type(e).__name__}"  # type only: messages may echo the prompt
        raise
    finally:
        if run:
            with suppress(Exception):
                run.end(outputs={"verdict": verdict}, error=None if verdict else error)
                run.patch()


async def ai_verdict(target, alternatives, q) -> tuple[str, str]:
    """Maps the judge's verdict to an outcome; a provider failure falls back to the rules."""
    try:
        verdict = await judge(target, alternatives, q)
    except (factory.ProviderError, factory.InvalidOutput, ValidationError) as e:
        log.warning("speech judge unavailable (%s), falling back to rules", type(e).__name__)
        return ("other_word" if one_other_word(alternatives) else "uncertain"), "rules"
    if verdict in ("heard", "close"):
        return ("recognized" if verdict == "heard" else "close"), "ai"
    # ponytail: "another word" vs "not sure" is a rule, not the LLM (it swapped them in tests).
    return ("other_word" if one_other_word(alternatives) else "uncertain"), "ai"


def _langsmith_run():
    if not settings.LANGSMITH_TRACING or not settings.LANGSMITH_API_KEY:
        return None
    try:
        run = RunTree(
            name="speech_judge",
            run_type="chain",
            inputs={},
            extra={"metadata": {"workflow": "speech_practice"}},
            ls_client=tracing.client(),
            project_name=settings.LANGSMITH_PROJECT,
        )
        run.post()
        return run
    except Exception as e:  # noqa: BLE001 - tracing must never break an attempt
        log.warning("LangSmith unavailable (%s)", type(e).__name__)
        return None


def _entry(
    label,
    *,
    from_goal,
    vocabulary_id=None,
    pictogram_id=None,
    image_path=None,
    glyph=None,
    audio_id=None,
):
    return {
        "label": label,
        "vocabulary_id": vocabulary_id,
        "pictogram_id": pictogram_id,
        "image_path": image_path,
        "glyph": glyph,
        "audio_id": audio_id,
        "difficulty": "phrase" if len(normalize(label).split()) > 1 else "word",
        "from_goal": from_goal,
    }


async def plan(db, user, child_id) -> list[dict]:
    """Speech Practice Planner: words from approved goals first, then the child's board;
    single words before phrases; within that, what the child has managed least so far."""
    await require_child_role(db, user, child_id, READ_ROLES)
    targets: dict[str, dict] = {}
    plans = await db.scalars(
        select(LearningPlan)
        .where(
            LearningPlan.child_id == child_id,
            LearningPlan.status == ReviewStatus.APPROVED,
            LearningPlan.deleted_at.is_(None),
        )
        .order_by(LearningPlan.created_at.desc())
    )
    for p in plans:
        for v in (p.plan.get("reused_vocabulary") or []) + (
            p.plan.get("proposed_vocabulary") or []
        ):
            label = (v.get("spoken") or v.get("label") or "").strip()
            if label and normalize(label) not in targets:
                targets[normalize(label)] = _entry(
                    label,
                    from_goal=True,
                    vocabulary_id=v.get("vocabulary_id") or v.get("id"),
                    pictogram_id=v.get("pictogram_id"),
                    image_path=v.get("image_path"),
                    glyph=v.get("glyph"),
                    audio_id=v.get("audio_id"),
                )
    board = await db.scalar(
        select(CommunicationBoard).where(
            CommunicationBoard.child_id == child_id,
            CommunicationBoard.is_default.is_(True),
            CommunicationBoard.deleted_at.is_(None),
        )
    )
    if board:
        tiles = await TileRepository(db).live_tiles(board.id, with_vocabulary=True)
        for t in to_snapshot(board, tiles).tiles:
            if not t.is_hidden and normalize(t.label) not in targets:
                p = t.pictogram
                targets[normalize(t.label)] = _entry(
                    t.label,
                    from_goal=False,
                    vocabulary_id=t.vocabulary_id,
                    pictogram_id=p.id if p else None,
                    image_path=p.image_path if p else None,
                    glyph=p.glyph if p else None,
                )
    words, _ = await history(db, child_id)
    now = datetime.now(UTC)
    for key, t in targets.items():
        w = words.get(key)
        t.update(
            attempts=w["attempts"] if w else 0,
            recognized=w["recognized"] if w else 0,
            box=box(w),
            due=is_due(w, now),
        )
    ordered = sorted(
        targets.values(),
        key=lambda t: (
            not t["due"],
            not t["from_goal"],
            t["difficulty"] == "phrase",
            t["box"],
            t["attempts"],
        ),
    )
    return ordered[:PLAN_SIZE]


def box(word: dict | None) -> int:
    return min(word["streak"], len(BOX_DAYS) - 1) if word else 0


def is_due(word: dict | None, now: datetime) -> bool:
    return not word or word["last_practiced"] + timedelta(days=BOX_DAYS[box(word)]) <= now


def _valid_history_entry(kind, client_id, payload):
    # Older generic event clients could submit incomplete speech rows.
    if kind == REVIEW:
        return (isinstance(payload.get("attempt_id"), str)
                and isinstance(payload.get("said_it"), bool))
    if not client_id.startswith("speech:"):
        return False
    try:
        UUID(client_id.removeprefix("speech:"))
    except ValueError:
        return False
    return (
        isinstance(payload.get("label"), str)
        and isinstance(payload.get("outcome"), str)
        and payload["outcome"] in {*TECHNICAL, *MISSES, "recognized"}
        and isinstance(payload.get("heard"), (str, type(None)))
    )


async def history(db, child_id) -> tuple[dict[str, dict], list[dict]]:
    """Speech Practice Memory. Per word (normalized label): outcomes, recognized streak, last
    practice and caregiver-accepted pronunciations; plus every attempt (oldest first) with its
    latest caregiver review. A caregiver's answer overrides the coach's."""
    rows = await db.execute(
        select(
            CommunicationEvent.event_type,
            CommunicationEvent.client_event_id,
            CommunicationEvent.occurred_at,
            CommunicationEvent.payload,
        )
        .where(
            CommunicationEvent.child_id == child_id,
            CommunicationEvent.event_type.in_([ATTEMPT, REVIEW]),
        )
        .order_by(CommunicationEvent.occurred_at.desc(), CommunicationEvent.id.desc())
        .limit(5000)  # ponytail: aggregated in Python; move to SQL past ~5k attempts per child
    )
    attempts, reviews = {}, {}
    for kind, client_id, at, p in reversed(rows.all()):
        if not _valid_history_entry(kind, client_id, p):
            log.warning("Invalid stored speech event omitted from history")
            continue
        if kind == REVIEW:
            reviews[p["attempt_id"]] = p["said_it"]  # oldest first, so the latest wins
        else:
            aid = client_id.removeprefix("speech:")
            attempts[aid] = {
                "attempt_id": aid,
                "label": p["label"],
                "outcome": p["outcome"],
                "judge": p.get("judge", "rules"),
                "heard": p.get("heard"),
                "occurred_at": at,
            }
    words: dict[str, dict] = {}
    for a in attempts.values():
        said = a["said_it"] = reviews.get(a["attempt_id"])
        outcome = a["outcome"]
        if said is True:
            outcome = "recognized"
        elif said is False and outcome == "recognized":
            outcome = "uncertain"
        w = words.setdefault(
            normalize(a["label"]),
            {"label": a["label"], "attempts": 0, "recognized": 0, "close": 0, "other_word": 0,
             "unclear": 0, "streak": 0, "confirmed": 0, "rejected": 0, "accepted": set()},
        )  # fmt: skip
        w["attempts"] += 1
        w["last_practiced"] = a["occurred_at"]
        if outcome == "recognized":
            w["recognized"] += 1
            w["streak"] += 1
        elif outcome not in TECHNICAL:
            w[MISSES[outcome]] += 1
            w["streak"] = 0
        if said is not None:
            w["confirmed" if said else "rejected"] += 1
        if said and a["heard"]:
            w["accepted"].add(a["heard"])
    return words, list(attempts.values())


async def summary(db, child_id) -> dict:
    """Per-word practice progress and how often caregivers agreed with the coach. Counts only,
    never the recogniser's text, so the planner agent may read it too."""
    words, attempts = await history(db, child_id)
    now = datetime.now(UTC)
    reviewed = [a for a in attempts if a["said_it"] is not None]
    keys = ("label", "attempts", "recognized", "close", "other_word", "unclear", "streak")
    return {
        "words": [
            {k: w[k] for k in keys}
            | {
                "box": box(w),
                "due": is_due(w, now),
                "last_practiced": w["last_practiced"],
                "caregiver_confirmed": w["confirmed"],
                "caregiver_rejected": w["rejected"],
                "accepted_pronunciations": len(w["accepted"]),
            }
            for w in sorted(words.values(), key=lambda w: w["last_practiced"], reverse=True)[:30]
        ],
        "coach_agreement": {
            "reviewed": len(reviewed),
            "agreed": sum((a["outcome"] == "recognized") == a["said_it"] for a in reviewed),
            "false_rejections": sum(
                a["outcome"] != "recognized" and a["said_it"] for a in reviewed
            ),
            "false_acceptances": sum(
                a["outcome"] == "recognized" and not a["said_it"] for a in reviewed
            ),
        },
    }


async def review_queue(db, user, child_id) -> list[dict]:
    """Recent attempts a caregiver can confirm, newest first. Exact rule matches are left out
    (near-certain); what the recogniser heard is shown to caregivers only, never the child."""
    await require_child_role(db, user, child_id, RECORD_EVENT_ROLES)
    _, attempts = await history(db, child_id)
    since = datetime.now(UTC) - timedelta(days=REVIEW_DAYS)
    keys = ("attempt_id", "label", "outcome", "heard", "occurred_at")
    return [
        {k: a[k] for k in keys}
        for a in reversed(attempts)
        if a["said_it"] is None
        and a["heard"]
        and a["occurred_at"] >= since
        and (a["outcome"], a["judge"]) != ("recognized", "rules")
    ][:10]


async def review(db, user, child_id, attempt_id, said_it: bool) -> dict:
    """A caregiver's "did the child say it?". Becomes ground truth for progress, an accepted
    pronunciation for this child when yes, and a label for measuring the coach."""
    await require_child_role(db, user, child_id, RECORD_EVENT_ROLES)
    found = await db.scalar(
        select(CommunicationEvent.id).where(
            CommunicationEvent.child_id == child_id,
            CommunicationEvent.event_type == ATTEMPT,
            CommunicationEvent.client_event_id == f"speech:{attempt_id}",
        )
    )
    if not found:
        raise NotFoundError()
    await EventRepository(db).insert_ignoring_duplicates(
        [
            {
                "child_id": child_id,
                "client_event_id": f"speech-review:{attempt_id}:{uuid4()}",
                "event_type": REVIEW,
                "occurred_at": datetime.now(UTC),
                "recorded_by_user_id": user.id,
                "payload": {"attempt_id": str(attempt_id), "said_it": said_it},
            }
        ]
    )
    await db.commit()
    return {"attempt_id": attempt_id, "said_it": said_it}


async def decide(target, alternatives, q, accepted=()) -> tuple[str, str]:
    """Exact match, then this child's caregiver-accepted pronunciations, then the AI judge."""
    if heard(target, alternatives):
        return "recognized", "rules"
    if any(heard(v, alternatives) for v in accepted):
        return "recognized", "caregiver"
    if not alternatives:
        return "no_speech", "rules"
    return await ai_verdict(target, alternatives, q)


async def assess(target: str, audio: bytes, accepted=()) -> tuple[str, str, dict, list[str]]:
    """Speech Analysis Worker: ffmpeg conversion, quality checks, Azure recognition, then
    decide(). Returns (outcome, judge, quality, alternatives)."""
    if len(audio) > MAX_BYTES:
        raise UnprocessableError("Recording too long")
    wav = await to_wav(audio)
    q, rate = quality(wav)
    if q["seconds"] < MIN_SECONDS:
        return "too_short", "rules", q, []
    if q["peak_db"] < MIN_PEAK_DB:
        return "too_quiet", "rules", q, []
    alternatives = await recognize(wav, rate)
    outcome, judged_by = await decide(target, alternatives, q, accepted)
    return outcome, judged_by, q, alternatives


async def attempt(db, user, child_id, attempt_id, target, vocabulary_id, audio: bytes) -> dict:
    """Speech Analysis Worker + Adaptive Practice Worker: assess the recording, record the
    outcome and suggest the next word. Retries with the same attempt_id are recorded once."""
    await require_child_role(db, user, child_id, RECORD_EVENT_ROLES)
    words, _ = await history(db, child_id)
    accepted = words.get(normalize(target), {}).get("accepted", set())
    await db.commit()  # don't hold a pooled transaction open during ffmpeg/Azure/LLM calls
    outcome, judged_by, q, alternatives = await assess(target, audio, accepted)
    # Access may have been revoked during recognition.
    await require_child_role(db, user, child_id, RECORD_EVENT_ROLES)
    inserted = await EventRepository(db).insert_ignoring_duplicates(
        [
            {
                "child_id": child_id,
                "client_event_id": f"speech:{attempt_id}",
                "event_type": CommunicationEventType.SPEECH_ATTEMPT,
                "occurred_at": datetime.now(UTC),
                "recorded_by_user_id": user.id,
                "payload": {
                    "label": target,
                    "vocabulary_id": str(vocabulary_id) if vocabulary_id else None,
                    "outcome": outcome,
                    "judge": judged_by,
                    # For caregiver review only; never returned to the child's screen.
                    "heard": normalize(alternatives[0])[:80] if alternatives else None,
                    **q,
                },
            }
        ]
    )
    if not inserted:
        # The unique constraint chooses the winner even for concurrent uploads.
        saved = await db.scalar(select(CommunicationEvent.payload).where(
            CommunicationEvent.child_id == child_id,
            CommunicationEvent.event_type == ATTEMPT,
            CommunicationEvent.client_event_id == f"speech:{attempt_id}",
        ))
        if not saved or saved.get("label") != target or saved.get("vocabulary_id") != (
            str(vocabulary_id) if vocabulary_id else None
        ):
            raise ConflictError("Attempt ID already used for another word")
        outcome, judged_by = saved["outcome"], saved["judge"]
        q = {key: saved[key] for key in ("seconds", "peak_db", "clipped")}
    await db.commit()
    log.info(
        "speech practice attempt outcome=%s judge=%s seconds=%s peak_db=%s",
        outcome,
        judged_by,
        q["seconds"],
        q["peak_db"],
    )
    targets = await plan(db, user, child_id)
    return {
        "attempt_id": attempt_id,
        "outcome": outcome,
        "judge": judged_by,
        "quality": q,
        "next": next((t for t in targets if normalize(t["label"]) != normalize(target)), None),
    }
