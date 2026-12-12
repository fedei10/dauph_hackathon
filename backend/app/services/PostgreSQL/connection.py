from contextlib import closing

import psycopg2

from app.core.config import settings


def get_postgres_connection():
    return psycopg2.connect(
        host=settings.POSTGRES_HOST.get_secret_value(),
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER.get_secret_value(),
        password=settings.POSTGRES_PASSWORD.get_secret_value(),
        dbname=settings.POSTGRES_DB.get_secret_value(),
        connect_timeout=5,  # keep /health from hanging when the DB is unreachable
    )


def test_postgres_connection() -> str:
    """Return the server version string; raises psycopg2.Error if the DB is unreachable."""
    with closing(get_postgres_connection()) as conn, conn.cursor() as cur:
        cur.execute("SELECT version();")
        return cur.fetchone()[0]
