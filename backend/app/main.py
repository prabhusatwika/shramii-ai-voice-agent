"""FastAPI application entrypoint with lifespan and CORS configuration."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.agents import router as agents_router
from app.api.routes.health import router as health_router
from app.api.routes.human_review import router as human_review_router
from app.api.routes.operations import router as operations_router
from app.core.config import get_settings
from app.db.mongodb import close_mongo_client, get_mongo_client
from app.db.postgres import close_postgres_engine


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown lifecycle for database resources."""
    get_mongo_client()
    yield
    await close_mongo_client()
    await close_postgres_engine()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Backend API for Shramii Voice AI Agent",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(agents_router)
    application.include_router(human_review_router)
    application.include_router(operations_router)

    @application.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "docs": "/docs",
            "health": "/health",
        }

    return application


app = create_app()
