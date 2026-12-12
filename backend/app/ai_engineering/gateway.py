"""FreeLLMAPI discovery and fail-closed, smoke-tested model selection."""

import re
from urllib.parse import urlsplit

import httpx
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import settings

STRICT = {"structured", "strict", "multilingual"}
REQUIRED = {
    "planner": STRICT | {"reasoning", "Plan"},
    "retrieval": {"tools"},
    "vocabulary": STRICT | {"Words"},
    "story": STRICT | {"Story"},
    "routine": STRICT | {"Story", "routine"},
    "exercise": STRICT | {"Match"},
    "report": STRICT | {"Focus"},
    "text": {"text"},
}
PROFILE = {
    "planner": "kelma-reasoning",
    "retrieval": "kelma-tools",
    "story": "kelma-multilingual",
    "routine": "kelma-multilingual",
    "report": "kelma-lightweight",
    "text": "kelma-lightweight",
    "vocabulary": "kelma-structured",
    "exercise": "kelma-structured",
}


class ProviderError(Exception):
    pass


class Verified(BaseModel):
    routes: set[str] = Field(min_length=1)
    capabilities: set[str]


class Registry(BaseModel):
    base_url: str
    models: dict[str, Verified] = Field(default_factory=dict)
    profiles: dict[str, list[str]] = Field(default_factory=dict)


def url():
    base = settings.FREELLMAPI_BASE_URL.rstrip("/")
    parts = urlsplit(base)
    if (
        not settings.FREELLMAPI_ENABLED
        or not settings.FREELLMAPI_API_KEY
        or parts.scheme not in {"https", "http"}
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or not parts.path.endswith("/v1")
    ):
        raise ProviderError("Check FreeLLMAPI configuration")
    return base


async def discover():
    headers = {"Authorization": "Bearer " + settings.FREELLMAPI_API_KEY.get_secret_value()}
    async with httpx.AsyncClient(timeout=5, trust_env=False) as http:
        response = await http.get(
            url() + "/models", params={"execution_status": "ready"}, headers=headers
        )
        response.raise_for_status()
        return {
            row["id"]: row
            for row in response.json()["data"]
            if row.get("available") and row.get("execution_status") == "ready"
        }


def registry():
    try:
        data = Registry.model_validate_json(settings.FREELLMAPI_REGISTRY.read_text())
    except (ValueError, OSError):
        raise ProviderError("Run the synthetic gateway capability tests") from None
    if data.base_url != url():
        raise ProviderError("Registry belongs to another gateway")
    return data


def choose(node, excluded=()):
    data = registry()
    requested = settings.FREELLMAPI_NODE_MODELS.get(node, settings.FREELLMAPI_MODEL)
    if requested == "auto":
        requested = "auto:" + PROFILE[node]
        if settings.LLM_DYNAMIC_ROUTING_ENABLED and requested not in data.profiles:
            # Application-side automatic selection is restricted to previously
            # verified provider pins. Never transmit an unrestricted auto ID.
            eligible = [
                name
                for name, item in data.models.items()
                if REQUIRED[node] <= item.capabilities
                and len(item.routes) == 1
                and not next(iter(item.routes)).lower().startswith("groq/")
                and next(iter(item.routes)).replace("/", ":", 1) not in excluded
            ]
            if not eligible:
                raise ProviderError("No verified provider pins")
            requested = eligible[0]
    profile = requested.startswith("auto:")
    if profile and (
        not re.fullmatch(r"auto:kelma-[a-z-]+", requested) or requested not in data.profiles
    ):
        raise ProviderError("No verified FreeLLMAPI chain")
    members = data.profiles[requested] if profile else [requested]
    routes = set()
    for member in members:
        verified = data.models.get(member)
        if not verified or not REQUIRED[node] <= verified.capabilities:
            raise ProviderError("Model has not passed the required probes")
        routes.update(verified.routes)
    if not routes or any(
        not re.fullmatch(r"[a-z0-9_-]+/[\w./:-]+", r) or r.lower().startswith("groq/")
        for r in routes
    ):
        raise ProviderError("Unsafe provider pool")
    if not profile:
        if len(routes) != 1:
            raise ProviderError("Ambiguous provider pin")
        requested = next(iter(routes)).replace("/", ":", 1)
    if profile and not settings.LLM_DYNAMIC_ROUTING_ENABLED and len(routes) != 1:
        raise ProviderError("Multi-model routing is disabled")
    return requested, routes


def chat(name, http):
    return ChatOpenAI(
        model=name,
        api_key=settings.FREELLMAPI_API_KEY,
        base_url=url(),
        use_responses_api=False,
        temperature=settings.LLM_TEMPERATURE,
        timeout=settings.LLM_TIMEOUT,
        max_retries=0,
        http_async_client=http,
        default_headers={"X-FreeLLM-Cache": "bypass"},
    )
