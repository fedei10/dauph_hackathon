import json
from pathlib import Path

import httpx
import pytest

from tests.optimization import LIMIT, Budget, examples, quality


def test_label_isolation_and_holdout():
    held = {
        r["input"] for r in json.loads(Path(__file__).with_name("synthetic_goals.json").read_text())
    }
    for name in ("planner", "story"):
        train, selection, labels = examples(name)
        assert len(train) == len(selection) == 10
        assert len(labels) == 20
        assert {json.loads(k)["goal"] for k in labels}.isdisjoint(held)
        assert all(
            set(row) == {"input"} and "interaction" not in json.loads(row["input"])
            for row in train + selection
        )
        assert quality(name, train[0]["input"], "invalid", labels) == 0
    with pytest.raises(ValueError):
        examples("safety")


@pytest.mark.parametrize("stop", [True, False])
def test_request_budget_includes_failures(tmp_path, stop):
    budget = Budget(tmp_path)
    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions",
        json={"model": "openai/gpt-oss-20b"},
    )
    for _ in range(1 if stop else LIMIT):
        assert budget.reserve(request)
        budget.record(httpx.Response(429 if stop else 400))
    with pytest.raises(RuntimeError):
        Budget(tmp_path).reserve(request)


async def test_transport_scope(tmp_path, monkeypatch):
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    pytest.importorskip("litellm")
    from tests.optimization import bounded_transport

    send = httpx.Client.send
    url = "https://api.groq.com/openai/v1/chat/completions"
    data = {"model": "openai/gpt-oss-20b"}
    mock = httpx.MockTransport(lambda _: httpx.Response(200))
    with bounded_transport(tmp_path):
        with httpx.Client(transport=mock) as client:
            client.post(url, json=data)
        async with httpx.AsyncClient(transport=mock) as client:
            await client.post(url, json=data)
    assert httpx.Client.send is send
    assert len((tmp_path / "requests.jsonl").read_text().splitlines()) == 2
