"""Health check endpoints for API, PostgreSQL, and MongoDB."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.mongodb import check_mongodb_health
from app.db.postgres import check_postgres_health

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Return general service health metadata."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@router.get("/health/postgres")
async def postgres_health_check() -> JSONResponse:
    """Check PostgreSQL connectivity and return structured status."""
    healthy, message = await check_postgres_health()
    if not healthy:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unhealthy",
                "database": "postgresql",
                "detail": message,
            },
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "ok",
            "database": "postgresql",
            "detail": message,
        },
    )


@router.get("/health/mongodb")
async def mongodb_health_check() -> JSONResponse:
    """Check MongoDB connectivity and return structured status."""
    healthy, message = await check_mongodb_health()
    if not healthy:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unhealthy",
                "database": "mongodb",
                "detail": message,
            },
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "ok",
            "database": "mongodb",
            "detail": message,
        },
    )
