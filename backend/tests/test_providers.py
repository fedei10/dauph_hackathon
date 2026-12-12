import pytest
from pydantic import SecretStr

from app.ai_engineering import factory
from app.core.config import settings


def test_factory(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("dummy"), raising=False)
    assert hasattr(factory, "model")
    llm = factory.model()
    assert llm.model_name == "openai/gpt-oss-120b"
    assert llm.max_retries == 2
    assert factory.tracer("demo", synthetic=False) is None


async def test_speech_cache(monkeypatch, tmp_path):
    import httpx

    from app.services import speech_service as speech

    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "AZURE_SPEECH_KEY", SecretStr("dummy"))
    monkeypatch.setattr(settings, "AZURE_SPEECH_REGION", "test")
    calls = []

    async def send(self, url, **kw):
        calls.append(kw["content"].decode())
        return httpx.Response(200, content=b"ID3audio", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", send)
    key = await speech.synthesize("مَاء & <test>")
    assert await speech.synthesize("مَاء & <test>") == key
    assert len(calls) == 1 and "مَاء &amp; &lt;test&gt;" in calls[0]
    assert speech.path_for(key).read_bytes() == b"ID3audio"
    assert await speech.synthesize("مَاء & <test>", settings.TTS_ALTERNATIVE_VOICE) != key

    async def fail(*a, **kw):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx.AsyncClient, "post", fail)
    with pytest.raises(speech.SpeechError):
        await speech.synthesize("آخر")


async def test_separate_groq_requests(monkeypatch):
    import json

    import httpx
    from langchain_groq import ChatGroq

    from scripts.smoke_ai import Output, lookup

    bodies = []

    async def respond(request):
        bodies.append(json.loads(request.content))
        message = {"role": "assistant", "content": '{"word":"عاوني"}'}
        if len(bodies) == 1:
            message = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "a1",
                        "type": "function",
                        "function": {"name": "lookup", "arguments": "{}"},
                    }
                ],
            }
        return httpx.Response(
            200,
            json={
                "id": "completion",
                "created": 0,
                "object": "chat.completion",
                "model": factory.PRIMARY,
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        groq = factory.Groq(
            ChatGroq(api_key="dummy", model=factory.PRIMARY, http_async_client=http)
        )
        [call] = await groq.select([lookup], {"goal": "help"})
        assert call["name"] == "lookup"
        result = await groq.generate(Output, "Copy the label", await lookup.ainvoke(call["args"]))
        assert result.word == "عاوني"
    assert "tools" in bodies[0] and "response_format" not in bodies[0]
    assert "tools" not in bodies[1] and bodies[1]["response_format"]["json_schema"]["strict"]


def test_opik_scope(monkeypatch):
    from opik.integrations.langchain import OpikTracer

    monkeypatch.setattr(settings, "OPIK_TRACK_DISABLE", False)
    monkeypatch.setattr(settings, "OPIK_API_KEY", SecretStr("synthetic"))
    monkeypatch.setenv("OPIK_API_KEY", "synthetic")
    monkeypatch.setattr(OpikTracer, "__init__", lambda self, **kw: vars(self).update(kw))
    assert factory.tracer("private") is None
    assert factory.tracer("abc", synthetic=True).metadata["run_id"] == "abc"
