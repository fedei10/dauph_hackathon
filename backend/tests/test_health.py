import psycopg2

from app.api.v1.endpoints import health


async def test_health_reports_real_postgres_version(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["postgres"]["connected"] is True
    assert r.json()["postgres"]["version"].startswith("PostgreSQL")


async def test_health_db_down_returns_503(client, monkeypatch):
    def refuse():
        raise psycopg2.OperationalError("connection refused")

    monkeypatch.setattr(health, "test_postgres_connection", refuse)
    r = await client.get("/api/v1/health")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "postgres": {"connected": False}}
