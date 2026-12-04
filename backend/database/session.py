"""Async database engine and session management."""

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.config import settings
from backend.database.config import (
    database_connect_args,
    database_url,
    max_overflow,
    normalize_database_url,
    pool_pre_ping,
    pool_size,
)


def create_engine_for_url(url: str) -> AsyncEngine:
    """Create a configured AsyncEngine suitable for SQLite or PostgreSQL."""
    normalized_url, connect_args = normalize_database_url(url)
    engine_kwargs: dict[str, Any] = {
        "echo": settings.debug,
        "connect_args": connect_args,
    }

    if not normalized_url.startswith("sqlite"):
        engine_kwargs.update(
            {
                "pool_size": pool_size,
                "max_overflow": max_overflow,
                "pool_pre_ping": pool_pre_ping,
            }
        )

    async_engine = create_async_engine(normalized_url, **engine_kwargs)

    if normalized_url.startswith("sqlite"):
        is_memory = ":memory:" in normalized_url

        @event.listens_for(async_engine.sync_engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

    return async_engine


engine = create_engine_for_url(database_url)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session and ensure cleanup after the request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
