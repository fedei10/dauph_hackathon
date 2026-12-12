"""Application errors and handlers. Every error leaves the API in the standard envelope:
{"code": <http status>, "message": "...", "data": <details or null>}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400
    default_message = "Bad request"

    def __init__(self, message: str | None = None, data: Any = None):
        self.message = message or self.default_message
        self.data = data
        super().__init__(self.message)


class UnauthorizedError(AppError):
    status_code = 401
    default_message = "Not authenticated"


class ForbiddenError(AppError):
    status_code = 403
    default_message = "You do not have permission to perform this action"


class NotFoundError(AppError):
    status_code = 404
    default_message = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    default_message = "Conflict with the current state of the resource"


class UnprocessableError(AppError):
    status_code = 422
    default_message = "The request is well-formed but semantically invalid"


def envelope(code: int, message: str, data: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "data": jsonable_encoder(data)}


def register_exception_handlers(app: FastAPI) -> None:
    # 4xx reasons go to request.state.error; log_requests (telemetry.py) writes
    # them on the request's single access line instead of a second log record.
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        request.state.error = f"{type(exc).__name__}: {exc.message}"
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            envelope(exc.status_code, exc.message, exc.data),
            status_code=exc.status_code,
            headers=headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        request.state.error = str(exc.detail)
        return JSONResponse(
            envelope(exc.status_code, str(exc.detail)),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()
        ]
        # Field paths and error types only: submitted values may be child data.
        request.state.error = "validation: " + ", ".join(
            f"{'.'.join(map(str, e['loc'] or ()))} {e['type']}" for e in errors
        )
        return JSONResponse(envelope(422, "Validation failed", errors), status_code=422)

    @app.exception_handler(IntegrityError)
    async def _integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        # Constraint names are useful in logs; the raw DB message never reaches the client.
        logger.warning("Integrity error: %s", exc.orig)
        request.state.error = "IntegrityError"
        return JSONResponse(
            envelope(409, "The request conflicts with existing data"), status_code=409
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Stack trace + trace context land in Loki (exception.stacktrace); the client
        # gets the trace ID to report instead of a bare "Internal Server Error".
        from app.core.telemetry import current_trace_id

        logger.exception(
            "Unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path
        )
        return JSONResponse(
            envelope(500, "Internal server error", {"trace_id": current_trace_id()}),
            status_code=500,
        )
