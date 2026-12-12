import logging

import psycopg2
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from opentelemetry import trace
from sqlalchemy import text

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.PostgreSQL.connection import test_postgres_connection

logger = logging.getLogger(__name__)
router = APIRouter()


# Sync def on purpose: FastAPI runs it in a threadpool, so the blocking psycopg2 call
# doesn't stall the event loop.
@router.get("/health")
def health():
    try:
        version = test_postgres_connection()
    except psycopg2.Error:
        # Details go to the logs only: driver errors can contain host/user names.
        logger.exception("Postgres health check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "postgres": {"connected": False}},
        )
    return {"status": "ok", "postgres": {"connected": True, "version": version}}


@router.get("/health/otel-check")
async def otel_check(fail: bool = False):
    """Observability self-test: emits a DB span and returns the active trace IDs.

    ?fail=true raises a controlled 500 (disabled when APP_ENV=production) so the
    full path — span exception, error log, Loki/Tempo records — can be verified.
    """
    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))
    if fail:
        if settings.APP_ENV == "production":
            return JSONResponse(status_code=403, content={"error": "otel-check fail is disabled"})
        try:
            raise RuntimeError("controlled otel-check failure")
        except RuntimeError:
            logger.exception("otel-check controlled failure")
            raise
    span = trace.get_current_span().get_span_context()
    logger.info("otel-check trace_id=%s", f"{span.trace_id:032x}" if span.is_valid else "none")
    return {
        "trace_id": f"{span.trace_id:032x}" if span.is_valid else None,
        "span_id": f"{span.span_id:016x}" if span.is_valid else None,
    }
