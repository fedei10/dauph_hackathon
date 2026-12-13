"""Speech practice coach: matching, audio quality, planner order, attempt recording."""

import io
import math
import subprocess
import uuid
import wave

import pytest
from sqlalchemy import func, select

from app.core.exceptions import UnprocessableError
from app.models import CommunicationEvent
from app.services import speech_practice_service as practice
from tests.conftest import STRANGER, auth


def wav(seconds=1.0, amplitude=0.3, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        n = int(seconds * rate)
        w.writeframes(
            b"".join(
                int(amplitude * 32767 * math.sin(2 * math.pi * 220 * i / rate)).to_bytes(
                    2, "little", signed=True
                )
                for i in range(n)
            )
        )
    return buf.getvalue()


def test_one_other_word_needs_one_agreed_word():
    assert practice.one_other_word(["مهبول", "مهبول."])  # real takes for حليب
    assert practice.one_other_word(["mama", "Mama."])
    assert not practice.one_other_word(["إحنا بالليل لحظة man", "إحنا بالليل لحظة. Man."])
    assert not practice.one_other_word(["خبز", "حليب"])  # alternatives disagree
    assert not practice.one_other_word(["ح"])  # a fragment
    assert not practice.one_other_word([])


def test_heard_matches_spelling_variants_not_other_words():
    assert practice.heard("ماء", ["ماء."])
    assert practice.heard("ماء", ["مَاءٌ"])  # harakat
    assert practice.heard("نحب ماء", ["أنا نحب ماء برشا"])  # inside a longer sentence
    assert practice.heard("فرحان", ["فرحانه"])  # one letter of slack on longer words
    assert not practice.heard("عاوني", ["أعودني"])  # what Azure really returned for عاوني
    assert not practice.heard("ماء", ["خبز"])
    assert not practice.heard("ماء", [])


def test_quality_measures_duration_level_and_rejects_non_wav():
    q, rate = practice.quality(wav(1.0, 0.3))
    assert rate == 16000 and q["seconds"] == 1.0 and -14 < q["peak_db"] < -10 and q["clipped"] == 0
    assert practice.quality(wav(1.0, 0.0))[0]["peak_db"] == -120.0
    with pytest.raises(UnprocessableError):
        practice.quality(b"not a wav")


async def post_attempt(
    client, child_id, target, audio, attempt_id=None, who=None, mime="audio/wav"
):
    return await client.post(
        f"/api/v1/speech/practice/{child_id}/attempts",
        params={"attempt_id": str(attempt_id or uuid.uuid4()), "target": target},
        content=audio,
        headers={**(auth(who) if who else auth()), "Content-Type": mime},
    )


async def test_plan_lists_board_words_single_words_first(client, seeded):
    r = await client.get(f"/api/v1/speech/practice/{seeded['child_id']}", headers=auth())
    assert r.status_code == 200
    items = r.json()["data"]
    assert len(items) == 24 and not any(t["from_goal"] for t in items)
    kinds = [t["difficulty"] for t in items]
    assert kinds == sorted(kinds, key=lambda k: k == "phrase")  # words before phrases
    assert "بيت الراحة" in [t["label"] for t in items if t["difficulty"] == "phrase"]


async def test_attempt_recognized_recorded_once_and_plan_adapts(client, seeded, db, monkeypatch):
    calls = []

    async def fake_recognize(audio, rate):
        calls.append(rate)
        return ["ماء."]

    monkeypatch.setattr(practice, "recognize", fake_recognize)
    child, attempt_id = seeded["child_id"], uuid.uuid4()
    for _ in range(2):  # a retry of the same attempt is recorded once
        r = await post_attempt(client, child, "ماء", wav(), attempt_id)
        assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["outcome"] == "recognized" and data["next"]["label"] != "ماء"
    assert calls == [16000, 16000]
    count = await db.scalar(
        select(func.count())
        .select_from(CommunicationEvent)
        .where(CommunicationEvent.client_event_id == f"speech:{attempt_id}")
    )
    assert count == 1
    plan = (await client.get(f"/api/v1/speech/practice/{child}", headers=auth())).json()["data"]
    water = next(t for t in plan if t["label"] == "ماء")
    assert water["attempts"] == 1 and water["recognized"] == 1
    assert plan.index(water) > 0  # practised words move behind unpractised ones


async def test_attempt_feedback_paths(client, seeded, monkeypatch):
    async def other_word(audio, rate):
        return ["خبز"]

    async def silence(audio, rate):
        return []

    async def mumbling(audio, rate):
        return ["إحنا بالليل لحظة man", "إحنا بالليل لحظة. Man."]  # a real take

    async def not_heard(target, alternatives, q):
        return "not_heard"

    child = seeded["child_id"]
    monkeypatch.setattr(practice, "recognize", other_word)
    monkeypatch.setattr(practice, "judge", not_heard)
    assert (await post_attempt(client, child, "ماء", wav())).json()["data"][
        "outcome"
    ] == "other_word"
    monkeypatch.setattr(practice, "recognize", mumbling)
    assert (await post_attempt(client, child, "ماء", wav())).json()["data"][
        "outcome"
    ] == "uncertain"
    monkeypatch.setattr(practice, "recognize", silence)
    assert (await post_attempt(client, child, "ماء", wav())).json()["data"][
        "outcome"
    ] == "no_speech"
    # Quality checks answer before any call to Azure.
    short = await post_attempt(client, child, "ماء", wav(0.1))
    assert short.json()["data"]["outcome"] == "too_short"
    quiet = await post_attempt(client, child, "ماء", wav(1, 0.001))
    assert quiet.json()["data"]["outcome"] == "too_quiet"
    r = await client.post(
        f"/api/v1/speech/practice/{child}/attempts",
        params={"attempt_id": str(uuid.uuid4()), "target": "ماء"},
        content=b"{}",
        headers={**auth(), "Content-Type": "application/json"},
    )
    assert r.status_code == 422


def encode(audio: bytes, *args: str) -> bytes:
    """What a browser uploads: the test tone re-encoded by ffmpeg (e.g. WebM/Opus)."""
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", *args, "pipe:1"],
        input=audio,
        capture_output=True,
        check=True,
    ).stdout


async def test_ffmpeg_converts_browser_recordings(client, seeded, monkeypatch):
    rates = []

    async def says_water(audio, rate):
        rates.append(rate)
        assert practice.quality(audio)[0]["seconds"] == pytest.approx(1.0, abs=0.05)
        return ["ماء"]

    monkeypatch.setattr(practice, "recognize", says_water)
    child = seeded["child_id"]
    for mime, args in (
        ("audio/webm;codecs=opus", ("-c:a", "libopus", "-f", "webm")),  # Chrome, Android
        ("audio/ogg", ("-c:a", "libopus", "-f", "ogg")),  # Firefox
        ("audio/wav", ("-ar", "48000", "-ac", "2", "-f", "wav")),  # stereo 48 kHz
    ):
        r = await post_attempt(client, child, "ماء", encode(wav(), *args), mime=mime)
        assert r.json()["data"]["outcome"] == "recognized", mime
    assert rates == [16000, 16000, 16000]
    # Not audio ffmpeg will read: a corrupt file, and a playlist that points at a local file.
    for body in (b"\x1aE\xdf\xa3 broken", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/hostname\n"):
        r = await post_attempt(client, child, "ماء", body, mime="audio/webm")
        assert r.status_code == 422


async def test_ai_judge_decides_only_when_rules_are_unsure(client, seeded, db, monkeypatch):
    from app.ai_engineering import factory

    seen = []

    async def dialect(audio, rate):
        return ["أعودني"]  # what Azure really returned for عاوني

    class Model:
        def __init__(self, verdict):
            self.verdict = verdict

        async def generate(self, schema, instruction, data):
            seen.append(data)
            if self.verdict is None:
                raise factory.ProviderError("down")
            return schema(verdict=self.verdict)

    child = seeded["child_id"]
    monkeypatch.setattr(practice, "recognize", dialect)
    for verdict, outcome, judge in (
        ("heard", "recognized", "ai"),
        ("close", "close", "ai"),
        ("not_heard", "other_word", "ai"),  # one clear different word
        (None, "other_word", "rules"),  # provider down: fall back to the rules
    ):
        monkeypatch.setattr(factory, "create", lambda v=verdict: Model(v))
        data = (await post_attempt(client, child, "عاوني", wav())).json()["data"]
        assert (data["outcome"], data["judge"]) == (outcome, judge)
    # The judge sees the target and the recogniser's text only — no ids, no audio.
    assert seen[0] == {
        "target": "عاوني",
        "heard": ["أعودني"],
        "audio": {"seconds": 1.0, "loudness_dbfs": seen[0]["audio"]["loudness_dbfs"]},
    }
    # An exact match never calls the judge.
    seen.clear()

    async def exact(audio, rate):
        return ["عاوني"]

    monkeypatch.setattr(practice, "recognize", exact)
    data = (await post_attempt(client, child, "عاوني", wav())).json()["data"]
    assert (data["outcome"], data["judge"], seen) == ("recognized", "rules", [])
    judges = await db.scalars(
        select(CommunicationEvent.payload["judge"].astext).where(
            CommunicationEvent.event_type == "speech_attempt"
        )
    )
    assert sorted(judges) == ["ai", "ai", "ai", "rules", "rules"]


async def test_strangers_cannot_plan_or_record(client, seeded):
    child = seeded["child_id"]
    r = await client.get(f"/api/v1/speech/practice/{child}", headers=auth(STRANGER))
    assert r.status_code == 404
    assert (await post_attempt(client, child, "ماء", wav(), who=STRANGER)).status_code == 404


async def test_caregiver_review_teaches_the_coach_this_childs_pronunciation(
    client, seeded, monkeypatch
):
    async def childs_way(audio, rate):
        return ["بيب", "بيب."]  # how this child says حليب (too far for the rule)

    async def not_heard(target, alternatives, q):
        return "not_heard"

    monkeypatch.setattr(practice, "recognize", childs_way)
    monkeypatch.setattr(practice, "judge", not_heard)
    child = seeded["child_id"]
    base = f"/api/v1/speech/practice/{child}"
    first = (await post_attempt(client, child, "حليب", wav())).json()["data"]
    assert (first["outcome"], first["judge"]) == ("other_word", "ai")
    queue = (await client.get(f"{base}/review", headers=auth())).json()["data"]
    assert [(q["label"], q["outcome"], q["heard"]) for q in queue] == [
        ("حليب", "other_word", "بيب")
    ]

    async def answer(said_it, who=None, attempt=None):
        return await client.post(
            f"{base}/review/{attempt or queue[0]['attempt_id']}",
            json={"said_it": said_it},
            headers=auth(who) if who else auth(),
        )

    assert (await answer(True, who=STRANGER)).status_code == 404
    assert (await answer(True, attempt=uuid.uuid4())).status_code == 404
    assert (await answer(True)).json()["data"]["said_it"] is True
    assert (await client.get(f"{base}/review", headers=auth())).json()["data"] == []
    # The confirmed pronunciation now counts for this child, decided without the LLM.
    second = (await post_attempt(client, child, "حليب", wav())).json()["data"]
    assert (second["outcome"], second["judge"]) == ("recognized", "caregiver")
    summary = (await client.get(f"{base}/summary", headers=auth())).json()["data"]
    milk = next(w for w in summary["words"] if w["label"] == "حليب")
    assert (milk["attempts"], milk["recognized"], milk["streak"], milk["box"]) == (2, 2, 2, 2)
    assert (milk["caregiver_confirmed"], milk["accepted_pronunciations"], milk["due"]) == (
        1,
        1,
        False,
    )
    assert summary["coach_agreement"] == {
        "reviewed": 1,
        "agreed": 0,
        "false_rejections": 1,
        "false_acceptances": 0,
    }
    # Changing their mind takes the pronunciation back.
    await answer(False)
    third = (await post_attempt(client, child, "حليب", wav())).json()["data"]
    assert (third["outcome"], third["judge"]) == ("other_word", "ai")


def test_spaced_repetition_boxes():
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    word = {"streak": 2, "last_practiced": now - timedelta(days=1)}
    assert practice.box(None) == 0 and practice.is_due(None, now)
    assert practice.box(word) == 2 and not practice.is_due(word, now)  # waits 2 days
    assert practice.is_due({**word, "last_practiced": now - timedelta(days=2)}, now)
    assert practice.box({**word, "streak": 9}) == 4  # capped at the last box
    assert practice.is_due({**word, "streak": 0}, now)  # a miss brings it back at once


def test_planner_sees_speech_practice_counts_only():
    from app.ai_engineering.graphs.personalization import prompt_data

    progress = {"label": "حليب", "attempts": 3, "recognized": 0, "close": 3, "other_word": 0}
    context = {
        "get_child_profile": {"language": "aeb"},
        "get_child_preferences": {},
        "get_existing_vocabulary": [],
        "get_activity_statistics": [],
        "get_speech_practice_summary": {"words": [progress | {"accepted_pronunciations": 1}]},
    }
    data = prompt_data({"goal": "يطلب حليب", "context": context}, "planner")
    assert data["speech_practice"] == [progress]


async def test_judge_failure_names_the_exception_on_the_langsmith_run(monkeypatch):
    """LangSmith showed bare `judge_failed`; the run must say why (type only, no message)."""
    from app.ai_engineering import factory

    class Run:
        def end(self, outputs, error):
            self.outputs, self.error = outputs, error

        def patch(self):
            pass

    class Down:
        async def generate(self, *a):
            raise factory.ProviderError("prompt text must not leak")

    run = Run()
    monkeypatch.setattr(practice, "_langsmith_run", lambda: run)
    monkeypatch.setattr(factory, "create", Down)
    q = {"seconds": 1.0, "peak_db": -20.0}
    with pytest.raises(factory.ProviderError):
        await practice.judge("عاوني", ["أعودني"], q)
    assert run.error == "judge_failed: ProviderError"
    assert run.outputs == {"verdict": None}
