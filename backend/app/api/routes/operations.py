"""FastAPI routes for dashboard summary, customer directory, and technician schedule."""

import logging
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.mongo_collections import AGENT_DECISION_LOGS_COLLECTION
from app.db.mongodb import get_mongo_database
from app.db.postgres import get_db_session
from app.models.entities import (
    CallResponse,
    Customer,
    ScheduleAssignment,
    Technician,
    Visit,
    WaitingListEntry,
)
from app.models.enums import AssignmentStatus, TimeSlot, VisitStatus, WaitingListStatus
from app.schemas.operations import (
    CustomerDirectoryItemRead,
    CustomerVisitSummaryRead,
    DashboardSummaryRead,
    RecentActivityRead,
    ScheduleOverviewRead,
    TechnicianScheduleRead,
    TechnicianSlotRead,
    UnassignedVisitRead,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["operations"])

_ALL_SLOTS = [TimeSlot.MORNING.value, TimeSlot.AFTERNOON.value, TimeSlot.EVENING.value]


async def _build_technician_schedules(
    session: AsyncSession,
) -> list[TechnicianScheduleRead]:
    techs = (
        await session.execute(select(Technician).order_by(Technician.id.asc()))
    ).scalars().all()

    active_rows = (
        await session.execute(
            select(ScheduleAssignment, Visit, Customer)
            .join(Visit, ScheduleAssignment.visit_id == Visit.id)
            .join(Customer, Visit.customer_id == Customer.id)
            .where(ScheduleAssignment.status == AssignmentStatus.ACTIVE.value)
        )
    ).all()

    by_tech_slot: dict[tuple[int, str], tuple[int, str, str]] = {}
    for assignment, visit, customer in active_rows:
        by_tech_slot[(assignment.technician_id, assignment.time_slot)] = (
            visit.id,
            customer.full_name,
            visit.appliance_type,
        )

    result: list[TechnicianScheduleRead] = []
    for tech in techs:
        slots: list[TechnicianSlotRead] = []
        booked = 0
        for slot_name in _ALL_SLOTS:
            match = by_tech_slot.get((tech.id, slot_name))
            if match is not None:
                booked += 1
                slots.append(
                    TechnicianSlotRead(
                        slot=slot_name,
                        visit_id=match[0],
                        customer_name=match[1],
                        appliance_type=match[2],
                        status="booked",
                    )
                )
            else:
                slots.append(
                    TechnicianSlotRead(
                        slot=slot_name,
                        status="available",
                    )
                )
        result.append(
            TechnicianScheduleRead(
                id=tech.id,
                name=tech.name,
                phone=tech.phone,
                specialty=tech.specialty,
                service_zone=tech.service_zone,
                is_active=tech.is_active,
                assigned_count=booked,
                max_slots=len(_ALL_SLOTS),
                slots=slots,
            )
        )
    return result


@router.get("/dashboard/summary", response_model=DashboardSummaryRead)
async def get_dashboard_summary(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DashboardSummaryRead:
    """Return live KPI metrics, technician availability, and recent agent activity."""
    visits = (await session.execute(select(Visit))).scalars().all()
    customers_by_id = {
        c.id: c
        for c in (await session.execute(select(Customer))).scalars().all()
    }
    visits_by_id = {v.id: v for v in visits}

    waiting_count = len(
        (
            await session.execute(
                select(WaitingListEntry).where(
                    WaitingListEntry.status == WaitingListStatus.WAITING.value
                )
            )
        )
        .scalars()
        .all()
    )

    technicians = await _build_technician_schedules(session)

    # Pull recent activity from MongoDB agent_decision_logs, falling back to PostgreSQL CallResponse
    recent_activity: list[RecentActivityRead] = []
    try:
        mongo_db = get_mongo_database()
        cursor = (
            mongo_db[AGENT_DECISION_LOGS_COLLECTION]
            .find({}, {"_id": 0})
            .sort("created_at", -1)
            .limit(10)
        )
        logs = await cursor.to_list(length=10)
        for idx, log in enumerate(logs):
            v_id = log.get("visit_id")
            c_id = log.get("customer_id")
            visit = visits_by_id.get(v_id) if v_id else None
            cust = customers_by_id.get(c_id) if c_id else None
            ts = log.get("created_at")
            recent_activity.append(
                RecentActivityRead(
                    id=f"MONGO-{idx}-{v_id or 0}",
                    visit_id=v_id,
                    customer_name=cust.full_name if cust else f"Customer #{c_id or '?'}",
                    appliance=visit.appliance_type if visit else "Appliance",
                    agent=str(log.get("agent_name", "decision_agent")).replace("_", " ").title(),
                    action=str(log.get("summary", "")),
                    status=visit.status if visit else str(log.get("decision_type", "pending")),
                    timestamp=ts.isoformat() if hasattr(ts, "isoformat") else str(ts or ""),
                )
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB activity read skipped: %s", type(exc).__name__)

    if not recent_activity:
        call_rows = (
            await session.execute(
                select(CallResponse).order_by(CallResponse.created_at.desc()).limit(10)
            )
        ).scalars().all()
        for call in call_rows:
            visit = visits_by_id.get(call.visit_id)
            cust = customers_by_id.get(call.customer_id)
            recent_activity.append(
                RecentActivityRead(
                    id=f"CALL-{call.id}",
                    visit_id=call.visit_id,
                    customer_name=cust.full_name if cust else f"Customer #{call.customer_id}",
                    appliance=visit.appliance_type if visit else "Appliance",
                    agent="Calling Agent",
                    action=call.notes or f"Outcome: {call.outcome}",
                    status=visit.status if visit else call.outcome,
                    timestamp=call.created_at.isoformat(),
                )
            )

    return DashboardSummaryRead(
        total_visits=len(visits),
        confirmed_visits=sum(1 for v in visits if v.status == VisitStatus.CONFIRMED.value),
        pending_visits=sum(1 for v in visits if v.status == VisitStatus.PENDING.value),
        cancelled_visits=sum(1 for v in visits if v.status == VisitStatus.CANCELLED.value),
        reschedule_required_visits=sum(
            1 for v in visits if v.status == VisitStatus.RESCHEDULE_REQUIRED.value
        ),
        escalated_visits=sum(1 for v in visits if v.status == VisitStatus.ESCALATED.value),
        urgent_cases=sum(1 for v in visits if v.is_urgent),
        waiting_list_count=waiting_count,
        technicians=technicians,
        recent_activity=recent_activity,
    )


@router.get("/customers", response_model=list[CustomerDirectoryItemRead])
async def list_customers(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[CustomerDirectoryItemRead]:
    """Return all customers from PostgreSQL with their visits and opt-out status."""
    customers = (
        await session.execute(select(Customer).order_by(Customer.id.asc()))
    ).scalars().all()
    visits = (
        await session.execute(select(Visit).order_by(Visit.id.asc()))
    ).scalars().all()
    waiting_entries = (
        await session.execute(select(WaitingListEntry).order_by(WaitingListEntry.id.asc()))
    ).scalars().all()

    visits_by_customer: dict[int, list[CustomerVisitSummaryRead]] = {}
    for v in visits:
        visits_by_customer.setdefault(v.customer_id, []).append(
            CustomerVisitSummaryRead(
                visit_id=v.id,
                appliance_type=v.appliance_type,
                issue_description=v.issue_description,
                scheduled_date=v.scheduled_date,
                time_slot=v.time_slot,
                status=v.status,
                is_urgent=v.is_urgent,
                escalation_reason=v.escalation_reason,
            )
        )

    waiting_by_customer = {w.customer_id: w.status for w in waiting_entries}

    return [
        CustomerDirectoryItemRead(
            id=c.id,
            full_name=c.full_name,
            phone=c.phone,
            address=c.address,
            landmark=c.landmark,
            preferred_language=c.preferred_language,
            opted_out=c.opted_out,
            visits=visits_by_customer.get(c.id, []),
            waiting_list_status=waiting_by_customer.get(c.id),
        )
        for c in customers
    ]


@router.get("/schedule", response_model=ScheduleOverviewRead)
async def get_technician_schedule(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ScheduleOverviewRead:
    """Return technician slot assignments plus cancelled/rescheduled visits."""
    technicians = await _build_technician_schedules(session)

    flagged_rows = (
        await session.execute(
            select(Visit, Customer)
            .join(Customer, Visit.customer_id == Customer.id)
            .where(
                Visit.status.in_(
                    [
                        VisitStatus.CANCELLED.value,
                        VisitStatus.RESCHEDULE_REQUIRED.value,
                        VisitStatus.ESCALATED.value,
                        VisitStatus.OPTED_OUT.value,
                    ]
                )
            )
            .order_by(Visit.id.asc())
        )
    ).all()

    waiting_count = len(
        (
            await session.execute(
                select(WaitingListEntry).where(
                    WaitingListEntry.status == WaitingListStatus.WAITING.value
                )
            )
        )
        .scalars()
        .all()
    )

    tomorrow = date.today() + timedelta(days=1)
    return ScheduleOverviewRead(
        scheduled_date=tomorrow,
        technicians=technicians,
        cancelled_or_rescheduled=[
            UnassignedVisitRead(
                visit_id=v.id,
                customer_name=c.full_name,
                appliance_type=v.appliance_type,
                scheduled_date=v.scheduled_date,
                time_slot=v.time_slot,
                status=v.status,
                escalation_reason=v.escalation_reason,
            )
            for v, c in flagged_rows
        ],
        waiting_list_count=waiting_count,
        generated_at=datetime.now(UTC),
    )
