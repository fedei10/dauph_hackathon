from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints import health
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.telemetry import configure_otel, log_requests
from app.services.agent_service import lifespan

app = FastAPI(
    lifespan=lifespan,
    title="Kelma API",
    version="0.1.0",
    description="Agentic AAC personalization platform. Authenticate with a Clerk session "
    "token (`Authorization: Bearer <token>`). Every response uses the envelope "
    "`{code, message, data}`; lists put `{items, pagination}` in `data`.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Trace-Id"],
)
app.middleware("http")(log_requests)
configure_otel(app)
register_exception_handlers(app)

app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(api_router, prefix="/api/v1")
