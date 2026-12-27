"""FastAPI routes for listing and resolving human review cases."""

import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.mongo_collections import AGENT_DECISION_LOGS_COLLECTION, AgentDecisionLogDoc
from app.db.mongodb import get_mongo_database
from app.db.postgres import get_db_session
from app.models.entities import Customer, ScheduleAssignment, Visit
from app.models.enums import AssignmentStatus, TimeSlot, VisitStatus
from app.schemas.agents import (
    HumanReviewCaseRead,
    HumanReviewResolveRequest,
    HumanReviewResolveResponse,
)
from app.services.schedule_service import (
    assign_visit_to_technician,
    cancel_visit_and_release_assignment,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/human-review", tags=["human-review"])


@router.get("", response_model=list[HumanReviewCaseRead])
async def list_human_review_cases(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[HumanReviewCaseRead]:
    """Return escalated, urgent, or unclear-slot visits requiring human review."""
    rows = (
        await session.execute(
            select(Visit, Customer)
            .join(Customer, Visit.customer_id == Customer.id)
            .where(
                or_(
                    Visit.status == VisitStatus.ESCALATED.value,
                    Visit.status == VisitStatus.RESCHEDULE_REQUIRED.value,
                    Visit.is_urgent.is_(True),
                )
            )
            .order_by(Visit.is_urgent.desc(), Visit.updated_at.desc())
        )
    ).all()

    return [
        HumanReviewCaseRead(
            visit_id=visit.id,
            customer_id=customer.id,
            customer_name=customer.full_name,
            phone=customer.phone,
            appliance_type=visit.appliance_type,
            issue_description=visit.issue_description,
            scheduled_date=visit.scheduled_date,
            time_slot=visit.time_slot,
            status=visit.status,
            is_urgent=visit.is_urgent,
            escalation_reason=visit.escalation_reason,
            updated_at=visit.updated_at,
        )
        for visit, customer in rows
    ]


@router.post("/{visit_id}/resolve", response_model=HumanReviewResolveResponse)
async def resolve_human_review_case(
    visit_id: int,
    payload: HumanReviewResolveRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> HumanReviewResolveResponse:
    """Resolve an escalated or reschedule-required visit transactionally."""
    visit = (
        await session.execute(
            select(Visit).where(Visit.id == visit_id).with_for_update()
        )
    ).scalar_one_or_none()
    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found",
        )

    assigned_tech_id: int | None = None
    message = ""

    try:
        if payload.resolution == "cancel":
            await cancel_visit_and_release_assignment(session, visit_id=visit.id)
            visit.is_urgent = False
            visit.escalation_reason = payload.notes or "Cancelled by human reviewer"
            message = "Visit cancelled and active assignment released."
        else:
            if payload.technician_id is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="technician_id is required to confirm or reschedule",
                )
            target_slot = (
                payload.time_slot.value if payload.time_slot else visit.time_slot
            )

            existing_active = (
                await session.execute(
                    select(ScheduleAssignment).where(
                        ScheduleAssignment.visit_id == visit.id,
                        ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
                    )
                )
            ).scalar_one_or_none()
            if existing_active is not None:
                existing_active.status = AssignmentStatus.REASSIGNED.value
                await session.flush()

            visit.time_slot = target_slot
            visit.status = VisitStatus.CONFIRMED.value
            visit.is_urgent = False
            visit.escalation_reason = None

            await assign_visit_to_technician(
                session,
                visit_id=visit.id,
                technician_id=payload.technician_id,
                assigned_date=visit.scheduled_date,
                time_slot=TimeSlot(target_slot),
            )
            assigned_tech_id = payload.technician_id
            past_tense = {
                "confirm": "confirmed",
                "reschedule": "rescheduled",
                "cancel": "cancelled",
            }[payload.resolution]
            message = (
                f"Visit {past_tense} with technician #{assigned_tech_id} "
                f"for {target_slot}."
            )

        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected technician is already booked for this time slot",
        ) from None
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None

    try:
        mongo_db = get_mongo_database()
        log_doc = AgentDecisionLogDoc(
            visit_id=visit.id,
            customer_id=visit.customer_id,
            agent_name="human_reviewer",
            decision_type=f"human_{payload.resolution}",
            summary=message,
            rule_triggered="human_review_resolution",
            metadata={
                "notes": payload.notes,
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )
        await mongo_db[AGENT_DECISION_LOGS_COLLECTION].insert_one(log_doc.model_dump())
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB audit log skipped: %s", type(exc).__name__)

    return HumanReviewResolveResponse(
        visit_id=visit.id,
        status=visit.status,
        assigned_technician_id=assigned_tech_id,
        time_slot=visit.time_slot,
        message=message,
    )
