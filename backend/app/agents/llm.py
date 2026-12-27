"""Hosted Groq LLM factory and LangSmith tracing configuration."""

import os
from typing import Any

from langchain_groq import ChatGroq
from langsmith import Client

from app.core.config import get_settings


def configure_langsmith_env() -> bool:
    """Propagate LangSmith tracing env vars safely without exposing secrets.

    Returns True only when tracing is enabled and a non-placeholder API key exists.
    """
    settings = get_settings()
    key = settings.langsmith_api_key.strip()
    has_real_key = bool(key and not key.startswith("your_"))
    tracing_enabled = settings.langchain_tracing_v2 or settings.langsmith_tracing
    if tracing_enabled and has_real_key:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = key
        os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project
        if settings.langsmith_endpoint.strip():
            endpoint = settings.langsmith_endpoint.strip()
            os.environ["LANGSMITH_ENDPOINT"] = endpoint
            os.environ["LANGCHAIN_ENDPOINT"] = endpoint
        if settings.langsmith_workspace_id.strip():
            os.environ["LANGSMITH_WORKSPACE_ID"] = settings.langsmith_workspace_id.strip()
        return True
    return False


def get_langsmith_client() -> Client:
    """Instantiate LangSmith Client configured with endpoint and optional workspace ID."""
    settings = get_settings()
    configure_langsmith_env()
    return Client(
        api_key=settings.langsmith_api_key.strip(),
        api_url=settings.langsmith_endpoint.strip() or None,
        workspace_id=settings.langsmith_workspace_id.strip() or None,
    )


def is_groq_configured() -> bool:
    """Return True when a non-placeholder Groq API key is present."""
    key = get_settings().groq_api_key.strip()
    return bool(key and not key.startswith("your_"))


def get_groq_llm() -> ChatGroq:
    """Instantiate hosted Groq ChatModel (never uses local LLMs)."""
    settings = get_settings()
    if not is_groq_configured():
        raise RuntimeError(
            "GROQ_API_KEY is not configured. Set a valid key in backend/.env."
        )
    return ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0.0,
        max_retries=2,
        timeout=30.0,
    )


def build_trace_config(
    *,
    run_name: str,
    customer_id: int,
    visit_id: int,
    scenario: str,
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Build LangGraph runnable config with LangSmith trace name and metadata."""
    configure_langsmith_env()
    config: dict[str, Any] = {
        "run_name": run_name,
        "metadata": {
            "project": get_settings().langchain_project,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "scenario": scenario,
        },
        "tags": ["shramii", "voice-ai", scenario],
    }
    if thread_id is not None:
        config["configurable"] = {"thread_id": thread_id}
    return config
