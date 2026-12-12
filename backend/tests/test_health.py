import os

# Fake settings so the test never needs the real .env. Port 1 on localhost refuses fast.
for key in (
    "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "CLERK_SECRET_KEY",
    "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB",
    "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY", "SUPABASE_JWKS_URL",
):
    os.environ.setdefault(key, "test")
os.environ["POSTGRES_HOST"] = "127.0.0.1"
os.environ["POSTGRES_PORT"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app.api.v1.endpoints import health  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_db_down_returns_503():
    r = client.get("/api/v1/health")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "postgres": {"connected": False}}


def test_health_db_up_returns_version(monkeypatch):
    monkeypatch.setattr(health, "test_postgres_connection", lambda: "PostgreSQL 16.0")
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "postgres": {"connected": True, "version": "PostgreSQL 16.0"}}
