"""PostgreSQL async engine, session factory, dependency, and health check."""

import logging
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_postgres_engine() -> AsyncEngine:
    """Return or lazily initialize the SQLAlchemy async engine."""
    global _engine, _session_factory
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
        )
        _session_factory = async_sessionmaker(
            bind=_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the async session factory, initializing the engine if needed."""
    if _session_factory is None:
        get_postgres_engine()
    assert _session_factory is not None
    return _session_factory


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async SQLAlchemy session."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def check_postgres_health() -> tuple[bool, str]:
    """Verify PostgreSQL connectivity without exposing credentials or raw traces."""
    try:
        engine = get_postgres_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, "PostgreSQL connection healthy"
    except Exception as exc:  # noqa: BLE001
        logger.warning("PostgreSQL health check failed: %s", type(exc).__name__)
        return False, "PostgreSQL is unavailable or requires credential configuration"


async def close_postgres_engine() -> None:
    """Dispose of the PostgreSQL async engine on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
