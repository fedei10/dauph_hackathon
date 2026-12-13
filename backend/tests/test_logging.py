"""Access log line carries route/status/reason; unhandled errors return the envelope."""

import logging
import uuid

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.exceptions import register_exception_handlers
from app.core.telemetry import log_requests
from tests.conftest import auth


async def test_access_log_has_route_and_reason(client, caplog):
    caplog.set_level(logging.INFO, logger="kelma.access")
    r = await client.get(f"/api/v1/children/{uuid.uuid4()}", headers=auth())
    assert r.status_code == 404
    rec = next(r for r in caplog.records if r.name == "kelma.access")
    assert rec.levelno == logging.WARNING
    assert rec.http_route == "/api/v1/children/{child_id}"
    assert rec.http_status == 404
    assert rec.user_id and rec.child_id
    assert rec.error.startswith("NotFoundError")


def test_remote_context_parents_a_sampled_span():
    # Regression: TraceFlags.SAMPLED (an int) crashed ParentBased sampling for
    # every agent run queued with a traceparent.
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

    from app.core.telemetry import remote_context

    tid = "4bf92f3577b34da6a3ce929d0e0e4736"
    tracer = TracerProvider(sampler=ParentBased(TraceIdRatioBased(1.0))).get_tracer("t")
    for flags, sampled in (("01", True), ("00", False)):
        span = tracer.start_span(
            "agent.run", context=remote_context(f"00-{tid}-00f067aa0ba902b7-{flags}")
        )
        assert f"{span.get_span_context().trace_id:032x}" == tid
        assert span.get_span_context().trace_flags.sampled is sampled
    assert remote_context("garbage") is None


async def test_unhandled_error_is_logged_and_enveloped(caplog):
    app = FastAPI()
    app.middleware("http")(log_requests)
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("kaboom")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/boom")
    assert r.status_code == 500
    assert r.json()["code"] == 500 and "trace_id" in r.json()["data"]
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert any(r.exc_info and "RuntimeError" in r.getMessage() for r in errors)
    assert any(r.name == "kelma.access" and r.http_status == 500 for r in errors)
