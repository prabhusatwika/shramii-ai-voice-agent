"""FastAPI routes for LangGraph call simulation and workflow results."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_shramii_graph
from app.agents.llm import build_trace_config, get_groq_llm, is_groq_configured
from app.agents.state import ShramiiAgentState
from app.db.mongo_collections import (
    AGENT_DECISION_LOGS_COLLECTION,
    CALL_TRANSCRIPTS_COLLECTION,
    EXTRACTED_CALL_DETAILS_COLLECTION,
)
from app.db.mongodb import get_mongo_database
from app.db.postgres import get_db_session
from app.models.entities import CallResponse, Customer, ScheduleAssignment, Visit
from app.models.enums import AssignmentStatus
from app.schemas.agents import (
    CallResponseSummary,
    CallSimulationStartRequest,
    CustomerReplyRequest,
    KeypadInputRequest,
    WorkflowExecutionResponse,
    WorkflowResultRead,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/calls", tags=["calls"])


def get_optional_llm() -> BaseChatModel | None:
    """Dependency returning ChatGroq when GROQ_API_KEY is configured, else None."""
    if not is_groq_configured():
        return None
    return get_groq_llm()


async def _execute_workflow_for_visit(
    *,
    session: AsyncSession,
    visit_id: int,
    customer_response: str,
    call_attempt: int,
    scenario: str,
    llm: BaseChatModel | None,
) -> WorkflowExecutionResponse:
    visit = (
        await session.execute(select(Visit).where(Visit.id == visit_id))
    ).scalar_one_or_none()
    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found",
        )

    customer = (
        await session.execute(select(Customer).where(Customer.id == visit.customer_id))
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    mongo_db = get_mongo_database()
    graph = build_shramii_graph(session=session, mongo_db=mongo_db, llm=llm)

    initial_state: ShramiiAgentState = {
        "customer_id": customer.id,
        "visit_id": visit.id,
        "call_status": "new",
        "customer_response": customer_response,
        "call_attempt": call_attempt,
        "appliance_issue": visit.issue_description,
        "address_landmark": customer.landmark,
        "preferred_time_slot": visit.time_slot,
        "extracted_details": {},
        "urgency_level": "urgent" if visit.is_urgent else "low",
        "rag_context": {},
        "decision": None,
        "decision_reason": None,
        "assigned_technician_id": None,
        "human_review_required": False,
        "errors": [],
        "transcript": [],
    }

    result = await graph.ainvoke(
        initial_state,
        config=build_trace_config(
            run_name=f"api-{scenario}",
            customer_id=customer.id,
            visit_id=visit.id,
            scenario=scenario,
        ),
    )

    if any("detail_agent_error" in err for err in result.get("errors", [])) and llm is None:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI inference is not configured on the server",
        )

    await session.commit()
    await session.refresh(visit)

    return WorkflowExecutionResponse(
        visit_id=visit.id,
        customer_id=customer.id,
        call_attempt=call_attempt,
        call_status=result.get("call_status", "unknown"),
        visit_status=visit.status,
        decision=result.get("decision"),
        decision_reason=result.get("decision_reason"),
        assigned_technician_id=result.get("assigned_technician_id"),
        human_review_required=bool(result.get("human_review_required", False)),
        urgency_level=result.get("urgency_level", "low"),
        rag_context=result.get("rag_context", {}),
        extracted_details=result.get("extracted_details", {}),
        transcript=result.get("transcript", []),
    )


@router.post("/simulate", response_model=WorkflowExecutionResponse)
async def start_call_simulation(
    payload: CallSimulationStartRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    llm: Annotated[BaseChatModel | None, Depends(get_optional_llm)],
) -> WorkflowExecutionResponse:
    """Start a call simulation for a scheduled visit."""
    return await _execute_workflow_for_visit(
        session=session,
        visit_id=payload.visit_id,
        customer_response=payload.initial_response,
        call_attempt=payload.call_attempt,
        scenario="simulate_start",
        llm=llm,
    )


@router.post("/{visit_id}/keypad", response_model=WorkflowExecutionResponse)
async def submit_keypad_response(
    visit_id: int,
    payload: KeypadInputRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    llm: Annotated[BaseChatModel | None, Depends(get_optional_llm)],
) -> WorkflowExecutionResponse:
    """Submit an IVR keypad press (0-9) for a visit."""
    combined = payload.key
    if payload.follow_up_text:
        combined = f"{payload.key} {payload.follow_up_text}"
    return await _execute_workflow_for_visit(
        session=session,
        visit_id=visit_id,
        customer_response=combined,
        call_attempt=payload.call_attempt,
        scenario=f"keypad_{payload.key}",
        llm=llm,
    )


@router.post("/{visit_id}/reply", response_model=WorkflowExecutionResponse)
async def submit_customer_reply(
    visit_id: int,
    payload: CustomerReplyRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    llm: Annotated[BaseChatModel | None, Depends(get_optional_llm)],
) -> WorkflowExecutionResponse:
    """Submit a free-text customer reply (English or Hindi) to the workflow."""
    return await _execute_workflow_for_visit(
        session=session,
        visit_id=visit_id,
        customer_response=payload.message,
        call_attempt=payload.call_attempt,
        scenario="customer_reply",
        llm=llm,
    )


@router.get("/{visit_id}/results", response_model=WorkflowResultRead)
async def get_workflow_results(
    visit_id: int,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WorkflowResultRead:
    """Retrieve combined PostgreSQL & MongoDB workflow results for a visit."""
    visit = (
        await session.execute(select(Visit).where(Visit.id == visit_id))
    ).scalar_one_or_none()
    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found",
        )

    customer = (
        await session.execute(select(Customer).where(Customer.id == visit.customer_id))
    ).scalar_one()

    assignment = (
        await session.execute(
            select(ScheduleAssignment).where(
                ScheduleAssignment.visit_id == visit.id,
                ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
            )
        )
    ).scalar_one_or_none()

    call_rows = (
        await session.execute(
            select(CallResponse)
            .where(CallResponse.visit_id == visit.id)
            .order_by(CallResponse.attempt_number.asc())
        )
    ).scalars().all()

    latest_transcript: list[dict[str, Any]] = []
    latest_extracted: dict[str, Any] | None = None
    decision_logs: list[dict[str, Any]] = []

    try:
        mongo_db = get_mongo_database()
        transcript_doc = await mongo_db[CALL_TRANSCRIPTS_COLLECTION].find_one(
            {"visit_id": visit.id},
            {"_id": 0},
            sort=[("created_at", -1)],
        )
        if transcript_doc:
            latest_transcript = transcript_doc.get("turns", [])

        extracted_doc = await mongo_db[EXTRACTED_CALL_DETAILS_COLLECTION].find_one(
            {"visit_id": visit.id},
            {"_id": 0},
            sort=[("created_at", -1)],
        )
        if extracted_doc:
            latest_extracted = extracted_doc

        cursor = (
            mongo_db[AGENT_DECISION_LOGS_COLLECTION]
            .find({"visit_id": visit.id}, {"_id": 0})
            .sort("created_at", -1)
            .limit(10)
        )
        decision_logs = await cursor.to_list(length=10)
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB read skipped for visit %s: %s", visit.id, type(exc).__name__)

    return WorkflowResultRead(
        visit_id=visit.id,
        customer_id=customer.id,
        customer_name=customer.full_name,
        appliance_type=visit.appliance_type,
        scheduled_date=visit.scheduled_date,
        time_slot=visit.time_slot,
        visit_status=visit.status,
        is_urgent=visit.is_urgent,
        escalation_reason=visit.escalation_reason,
        assigned_technician_id=assignment.technician_id if assignment else None,
        call_responses=[CallResponseSummary.model_validate(r) for r in call_rows],
        latest_transcript=latest_transcript,
        latest_extracted_details=latest_extracted,
        decision_logs=decision_logs,
    )
