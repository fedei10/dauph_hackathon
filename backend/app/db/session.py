"""Async engine, session factory and the FastAPI session dependency."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

CONNECT_ARGS = {
    "ssl": settings.POSTGRES_SSLMODE,
    # ponytail: prepared-statement cache off so Supabase's transaction pooler (PgBouncer, port 6543)
    # works; costs a little per-query planning. Re-enable if you only use the direct/session port.
    "statement_cache_size": 0,
    "server_settings": {"timezone": "UTC"},
}

engine = create_async_engine(
    settings.database_url, pool_pre_ping=True, connect_args=CONNECT_ARGS
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """One session per request; services commit explicitly, anything uncommitted rolls back."""
    async with SessionLocal() as session:
        yield session
