"""Test setup: a separate Postgres test database and Clerk-shaped tokens signed locally.

The test DB defaults to the local container started by `make test-db`
(postgresql://kelma:kelma@127.0.0.1:55432/kelma_test). Override with TEST_POSTGRES_*.
Its name must end in `_test`: the suite drops and recreates every table.

Auth is not mocked: tokens are RS256 JWTs signed with a key generated here, and the app
verifies them through the Clerk SDK in networkless mode (CLERK_JWT_KEY = our public key).
"""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

BACKEND_DIR = Path(__file__).resolve().parents[1]

TEST_DB = {
    "POSTGRES_HOST": os.environ.get("TEST_POSTGRES_HOST", "127.0.0.1"),
    "POSTGRES_PORT": os.environ.get("TEST_POSTGRES_PORT", "55432"),
    "POSTGRES_USER": os.environ.get("TEST_POSTGRES_USER", "kelma"),
    "POSTGRES_PASSWORD": os.environ.get("TEST_POSTGRES_PASSWORD", "kelma"),
    "POSTGRES_DB": os.environ.get("TEST_POSTGRES_DB", "kelma_test"),
    "POSTGRES_SSLMODE": os.environ.get("TEST_POSTGRES_SSLMODE", "disable"),
}
if TEST_DB["POSTGRES_HOST"] not in ("127.0.0.1", "localhost", "::1") or not TEST_DB[
    "POSTGRES_DB"
].endswith("_test"):
    raise RuntimeError(
        "Refusing to run: TEST_POSTGRES_DB must end with '_test' (the suite drops all tables)."
    )

SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
AUTHORIZED_PARTY = "http://localhost:3000"

# Environment variables take precedence over backend/.env, so nothing real is used.
os.environ.update(
    {
        **TEST_DB,
        "APP_ENV": "test",
        "OTEL_ENABLED": "false",  # keep deliberate test failures out of the dev Loki/Tempo
        "ALLOW_DEMO_SYMBOLS": "false",
        "IMAGE_GENERATION_ENABLED": "false",
        "PICTOGRAM_STORAGE": "local",
        "AGENT_MEMORY_ENABLED": "false",
        "AGENT_CONTEXT_ENABLED": "true",
        "AGENT_MODEL_CALL_LIMIT": "10",
        "MEMORY_MIN_SCORE": "0.37",
        "LLM_PROVIDER": "groq",
        "LLM_NODE_MODELS": "{}",
        "FREELLMAPI_NODE_MODELS": "{}",
        "FREELLMAPI_API_KEY": "",
        "LLM_DYNAMIC_ROUTING_ENABLED": "false",
        "LLM_FALLBACK_ENABLED": "true",
        "FREELLMAPI_ENABLED": "true",
        "LLM_MODEL": "openai/gpt-oss-120b",
        "LLM_MAX_RETRIES": "2",
        "LANGSMITH_TRACING": "false",
        "LANGSMITH_API_KEY": "",
        "GROQ_API_KEY": "",
        "AZURE_SPEECH_KEY": "",
        "CLOUDFLARE_API_TOKEN": "",
        "CLOUDFLARE_ACCOUNT_ID": "",
        "LANGCHAIN_TRACING_V2": "false",
        "OPIK_TRACK_DISABLE": "true",
        "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY": "pk_test_dummy",
        "CLERK_SECRET_KEY": "sk_test_dummy",
        "CLERK_JWT_KEY": SIGNING_KEY.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode(),
        "CLERK_AUTHORIZED_PARTIES": f'["{AUTHORIZED_PARTY}"]',
        "SUPABASE_URL": "http://supabase.invalid",
        "SUPABASE_PUBLISHABLE_KEY": "test",
        "SUPABASE_SECRET_KEY": "test",
        "SUPABASE_JWKS_URL": "http://supabase.invalid/jwks",
    }
)

# App imports only after the environment is set (settings are read once, at import).
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.db.base import Base
from app.db.session import SessionLocal, engine

if (
    engine.url.host != TEST_DB["POSTGRES_HOST"]
    or engine.url.database != TEST_DB["POSTGRES_DB"]
    or engine.url.port != int(TEST_DB["POSTGRES_PORT"])
):
    raise RuntimeError("Invalid test database binding")
from app.main import app
from scripts.seed import seed

CAREGIVER = "user_test_caregiver"
STRANGER = "user_test_stranger"


def make_token(
    sub: str,
    *,
    azp: str = AUTHORIZED_PARTY,
    expires_in: int = 300,
    key: rsa.RSAPrivateKey = SIGNING_KEY,
) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": sub,
        "sid": f"sess_{sub}",
        "azp": azp,
        "iss": "https://test.clerk.accounts.dev",
        "iat": int(now.timestamp()) - 5,
        "nbf": int(now.timestamp()) - 5,
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    return jwt.encode(claims, key, algorithm="RS256")


def auth(sub: str = CAREGIVER) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub)}"}


def run_alembic(*args: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Fresh schema built by the real migrations (not create_all)."""
    run_alembic("downgrade", "base")
    run_alembic("upgrade", "head")


@pytest.fixture(scope="session", autouse=True)
async def dispose_engine():
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_tables():
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    yield


@pytest.fixture
async def db():
    async with SessionLocal() as session:
        yield session


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def seeded(db):
    """Adam + 24-tile Derja board + catalog + example events, owned by CAREGIVER."""
    return await seed(db, CAREGIVER)
