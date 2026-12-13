"""Exercise FastAPI serialization, auth and PostgreSQL against the live OpenAPI contract."""

import json
from uuid import uuid4

import pytest
import schemathesis as st
from httpx import ASGITransport, AsyncClient
from hypothesis import given, settings, strategies
from schemathesis import GenerationMode
from starlette.applications import Starlette
from starlette.routing import Mount

from tests.conftest import app, auth

# The schema loader and auth probes run in TestClient threads. Mount the
# ASGI app so they never start the queue or its DB pool on a second loop.
schema = st.openapi.from_asgi("/openapi.json", Starlette(routes=[Mount("/", app=app)]))
API = "/api/v1"


@pytest.mark.parametrize(
    "path,method",
    [
        ("/children", "GET"),
        ("/agents/plan", "POST"),
        ("/agents/runs/{run_id}/approve", "POST"),
        ("/agents/runs/{run_id}/revise", "POST"),
        ("/speech/practice/{child_id}/review/{attempt_id}", "POST"),
    ],
)
@pytest.mark.parametrize("mode", [GenerationMode.POSITIVE, GenerationMode.NEGATIVE])
@settings(max_examples=8, derandomize=True, deadline=1000)
@given(data=strategies.data())
async def test_generated_contract(path, method, mode, data):
    operation = schema[API + path][method]
    credentials = auth()
    case = data.draw(operation.as_strategy(generation_mode=mode, headers=credentials))
    kwargs = case.as_transport_kwargs(base_url="http://test")
    if "data" in kwargs:
        kwargs["content"] = kwargs.pop("data")
    async with AsyncClient(
        cookies=kwargs.pop("cookies", None),
        transport=ASGITransport(app=app, raise_app_exceptions=False),
    ) as client:
        response = await client.request(**kwargs)
    assert response.status_code < 500
    assert response.json()["code"] == response.status_code
    case.validate_response(response, headers=credentials)


@pytest.mark.parametrize("suffix", ["", "/review", "/summary"])
async def test_speech_success_and_auth_contract(client, seeded, suffix):
    path = API + "/speech/practice/{child_id}" + suffix
    operation = schema[path]["GET"]
    params = {"child_id": str(seeded["child_id"])}
    for headers, status in [({}, 401), ({"Authorization": "Bearer broken"}, 401), (auth(), 200)]:
        response = await client.get(path.format(**params), headers=headers)
        assert response.status_code == status
        operation.Case(path_parameters=params, headers=headers).validate_response(
            response, headers=headers
        )


async def test_invalid_approval_and_malformed_goal(client):
    for path, value in [
        ("/agents/plan", b'{"child_id":'),
        ("/agents/runs/{run_id}/approve", json.dumps({"draft_version": True}).encode()),
    ]:
        operation = schema[API + path]["POST"]
        params = {"run_id": str(uuid4())} if "{run_id}" in path else {}
        response = await client.post(
            (API + path).format(**params),
            headers={**auth(), "Content-Type": "application/json"},
            content=value,
        )
        assert response.status_code == 422
        operation.Case(path_parameters=params).validate_response(response)


async def test_page_cannot_overflow_postgres_offset(client):
    response = await client.get(API + "/children?page=36893488147419103232", headers=auth())
    assert response.status_code == 422


@pytest.mark.parametrize("value,status", [(1.0, 404), (True, 422), ("1", 422), (1.5, 422)])
async def test_version_is_a_json_integer(client, value, status):
    response = await client.post(
        API + f"/agents/runs/{uuid4()}/approve", json={"draft_version": value}, headers=auth()
    )
    assert response.status_code == status
