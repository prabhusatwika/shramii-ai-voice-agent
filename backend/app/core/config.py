"""Application configuration powered by pydantic-settings."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings for the Shramii backend."""

    app_name: str = Field(default="Shramii Voice AI Agent API")
    app_env: str = Field(default="development")
    app_host: str = Field(default="127.0.0.1")
    app_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:3000")

    # PostgreSQL
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/shramii"
    )

    # MongoDB
    mongodb_url: str = Field(default="mongodb://localhost:27017")
    mongodb_database: str = Field(default="shramii_logs")

    # LLM & Observability
    groq_api_key: str = Field(default="")
    groq_model: str = Field(default="openai/gpt-oss-20b")
    langsmith_api_key: str = Field(default="")
    langsmith_endpoint: str = Field(default="https://api.smith.langchain.com")
    langsmith_tracing: bool = Field(default=False)
    langsmith_workspace_id: str = Field(default="")
    langchain_tracing_v2: bool = Field(default=False)
    langchain_project: str = Field(default="shramii-voice-ai-agent")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
