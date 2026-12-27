"""LangGraph multi-agent workflow assembly and conditional routing."""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.nodes import (
    calling_agent_node,
    decision_agent_node,
    detail_agent_node,
    human_review_node,
)
from app.agents.state import ShramiiAgentState


def route_after_calling(state: ShramiiAgentState) -> str:
    """Conditional edge after Calling Agent."""
    status = state.get("call_status", "")
    if status in {"already_opted_out", "answered", "invalid_key", "unanswered"}:
        return "end"
    if status == "opt_out_requested":
        return "decision_agent"
    return "detail_agent"


def route_after_decision(state: ShramiiAgentState) -> str:
    """Conditional edge after Decision Agent."""
    if state.get("human_review_required"):
        return "human_review"
    return "end"


def build_shramii_graph(
    *,
    session: AsyncSession,
    mongo_db: Any = None,
    llm: BaseChatModel | None = None,
) -> CompiledStateGraph:
    """Compile the executable Calling -> Detail -> Decision -> Human Review graph."""

    async def _calling(state: ShramiiAgentState) -> dict[str, Any]:
        try:
            return await calling_agent_node(state, session=session, mongo_db=mongo_db)
        except Exception as exc:  # noqa: BLE001
            errors = list(state.get("errors", []))
            errors.append(f"calling_agent_error: {type(exc).__name__}")
            return {
                "call_status": "error",
                "human_review_required": True,
                "decision": "error",
                "decision_reason": "Calling agent encountered an unexpected error.",
                "errors": errors,
            }

    async def _detail(state: ShramiiAgentState) -> dict[str, Any]:
        try:
            return await detail_agent_node(state, llm=llm, mongo_db=mongo_db)
        except Exception as exc:  # noqa: BLE001
            errors = list(state.get("errors", []))
            errors.append(f"detail_agent_error: {type(exc).__name__}")
            return {
                "human_review_required": True,
                "decision": "error",
                "decision_reason": "Detail agent failed to extract structured details.",
                "errors": errors,
            }

    async def _decision(state: ShramiiAgentState) -> dict[str, Any]:
        if state.get("errors"):
            return {
                "human_review_required": True,
                "decision": "escalate_error",
                "decision_reason": "Escalated due to upstream agent error.",
            }
        try:
            return await decision_agent_node(state, session=session, mongo_db=mongo_db)
        except Exception as exc:  # noqa: BLE001
            errors = list(state.get("errors", []))
            errors.append(f"decision_agent_error: {type(exc).__name__}")
            return {
                "human_review_required": True,
                "decision": "escalate_error",
                "decision_reason": "Decision agent encountered a database or rule error.",
                "errors": errors,
            }

    workflow = StateGraph(ShramiiAgentState)
    workflow.add_node("calling_agent", _calling)
    workflow.add_node("detail_agent", _detail)
    workflow.add_node("decision_agent", _decision)
    workflow.add_node("human_review", human_review_node)

    workflow.add_edge(START, "calling_agent")
    workflow.add_conditional_edges(
        "calling_agent",
        route_after_calling,
        {
            "detail_agent": "detail_agent",
            "decision_agent": "decision_agent",
            "end": END,
        },
    )
    workflow.add_edge("detail_agent", "decision_agent")
    workflow.add_conditional_edges(
        "decision_agent",
        route_after_decision,
        {
            "human_review": "human_review",
            "end": END,
        },
    )
    workflow.add_edge("human_review", END)

    return workflow.compile()
