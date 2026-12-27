"""MongoDB async client using pymongo.AsyncMongoClient and health check."""

import logging

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_mongo_client: AsyncMongoClient | None = None


def get_mongo_client() -> AsyncMongoClient:
    """Return or lazily initialize the AsyncMongoClient."""
    global _mongo_client
    if _mongo_client is None:
        settings = get_settings()
        _mongo_client = AsyncMongoClient(
            settings.mongodb_url,
            serverSelectionTimeoutMS=2000,
            connectTimeoutMS=2000,
        )
    return _mongo_client


def get_mongo_database() -> AsyncDatabase:
    """Return the configured MongoDB database reference."""
    settings = get_settings()
    client = get_mongo_client()
    return client[settings.mongodb_database]


async def check_mongodb_health() -> tuple[bool, str]:
    """Ping MongoDB without exposing connection strings or internal details."""
    try:
        client = get_mongo_client()
        await client.admin.command("ping")
        return True, "MongoDB connection healthy"
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB health check failed: %s", type(exc).__name__)
        return False, "MongoDB is unavailable"


async def close_mongo_client() -> None:
    """Close the AsyncMongoClient cleanly on application shutdown."""
    global _mongo_client
    if _mongo_client is not None:
        client = _mongo_client
        _mongo_client = None
        try:
            await client.close()
        except RuntimeError:
            # Ignore if the client was bound to an already-closed event loop.
            pass
