import logging

import psycopg2
from fastapi import APIRouter
from fastapi.responses import JSONResponse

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
