"""Tests for FastAPI startup and health endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.api.routes import health as health_routes
from app.db import mongodb, postgres
from app.main import app


def test_app_startup_and_root() -> None:
    """Application lifespan starts and shuts down cleanly."""
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["docs"] == "/docs"
        assert data["health"] == "/health"


def test_general_health_endpoint() -> None:
    """GET /health returns 200 with structured service metadata."""
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "service" in data
        assert "environment" in data


def test_postgres_health_failure_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /health/postgres returns 503 and hides sensitive details on failure."""

    async def fake_fail() -> tuple[bool, str]:
        return False, "PostgreSQL is unavailable or requires credential configuration"

    monkeypatch.setattr(health_routes, "check_postgres_health", fake_fail)

    with TestClient(app) as client:
        response = client.get("/health/postgres")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"] == "postgresql"
        assert "password" not in data["detail"].lower()


def test_mongodb_health_failure_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /health/mongodb returns 503 and hides sensitive details on failure."""

    async def fake_fail() -> tuple[bool, str]:
        return False, "MongoDB is unavailable"

    monkeypatch.setattr(health_routes, "check_mongodb_health", fake_fail)

    with TestClient(app) as client:
        response = client.get("/health/mongodb")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"] == "mongodb"
        assert "mongodb://" not in data["detail"]


@pytest.mark.asyncio
async def test_postgres_check_catches_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """check_postgres_health catches driver errors without leaking credentials."""

    def broken_engine() -> object:
        raise RuntimeError("secret-db-password-must-not-leak")

    monkeypatch.setattr(postgres, "get_postgres_engine", broken_engine)
    ok, message = await postgres.check_postgres_health()
    assert ok is False
    assert "secret-db-password-must-not-leak" not in message


@pytest.mark.asyncio
async def test_mongodb_check_catches_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """check_mongodb_health catches client errors without leaking connection URIs."""

    def broken_client() -> object:
        raise RuntimeError("mongodb://user:pass@host:27017")

    monkeypatch.setattr(mongodb, "get_mongo_client", broken_client)
    ok, message = await mongodb.check_mongodb_health()
    assert ok is False
    assert "mongodb://" not in message
