"""Automated tests for all 8 Shramii multi-agent scenarios, RAG, and LangSmith config."""

from collections.abc import AsyncGenerator
from datetime import date, timedelta
from typing import Any

import pytest
import pytest_asyncio
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_shramii_graph
from app.agents.llm import build_trace_config, configure_langsmith_env
from app.agents.state import DetailExtractionResult, ShramiiAgentState
from app.db.postgres import close_postgres_engine, get_postgres_engine
from app.models.entities import (
    CallResponse,
    Customer,
    ScheduleAssignment,
    Technician,
    Visit,
    WaitingListEntry,
)
from app.models.enums import AssignmentStatus, TimeSlot, VisitStatus, WaitingListStatus
from app.rag.knowledge_base import query_knowledge_base
from app.services.schedule_service import assign_visit_to_technician


class _FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    async def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(doc)


class _FakeMongoDB:
    def __init__(self) -> None:
        self.collections: dict[str, _FakeCollection] = {}

    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self.collections:
            self.collections[name] = _FakeCollection()
        return self.collections[name]


class _FakeStructuredRunnable:
    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    async def ainvoke(self, _messages: Any) -> DetailExtractionResult:
        return self._result


class _FakeLLM:
    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    def with_structured_output(self, _schema: type[BaseModel]) -> _FakeStructuredRunnable:
        return _FakeStructuredRunnable(self._result)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Isolated PostgreSQL session rolled back after each test."""
    engine = get_postgres_engine()
    async with engine.connect() as conn:
        trans = await conn.begin()
        async with AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session
        await trans.rollback()
    await close_postgres_engine()


def _base_state(customer: Customer, visit: Visit, response: str) -> ShramiiAgentState:
    return {
        "customer_id": customer.id,
        "visit_id": visit.id,
        "call_status": "new",
        "customer_response": response,
        "call_attempt": 1,
        "appliance_issue": visit.issue_description,
        "address_landmark": customer.landmark,
        "preferred_time_slot": visit.time_slot,
        "extracted_details": {},
        "urgency_level": "low",
        "rag_context": {},
        "decision": None,
        "decision_reason": None,
        "assigned_technician_id": None,
        "human_review_required": False,
        "errors": [],
        "transcript": [],
    }


async def _create_customer_and_visit(
    session: AsyncSession,
    *,
    suffix: str,
    slot: TimeSlot = TimeSlot.MORNING,
    language: str = "en",
) -> tuple[Customer, Visit]:
    tomorrow = date.today() + timedelta(days=1)
    customer = Customer(
        full_name=f"Test User {suffix}",
        phone=f"+91-90000-88{suffix}",
        address=f"House {suffix}, Sector 10, Delhi",
        landmark="Near Metro Gate",
        preferred_language=language,
    )
    session.add(customer)
    await session.flush()

    visit = Visit(
        customer_id=customer.id,
        appliance_type="Split AC",
        issue_description="General checkup",
        scheduled_date=tomorrow,
        time_slot=slot.value,
        status=VisitStatus.PENDING.value,
    )
    session.add(visit)
    await session.flush()
    return customer, visit


@pytest.mark.asyncio
async def test_scenario_1_customer_presses_7(db_session: AsyncSession) -> None:
    """Scenario 1: Invalid IVR key 7 records response and routes to END."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="001")
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo)

    result = await graph.ainvoke(_base_state(customer, visit, "7"))
    assert result["call_status"] == "invalid_key"
    assert result["decision"] is None

    call_row = (
        await db_session.execute(
            select(CallResponse).where(CallResponse.visit_id == visit.id)
        )
    ).scalar_one()
    assert call_row.outcome == "invalid_key"
    assert call_row.key_pressed == "7"
    assert len(mongo["call_transcripts"].docs) == 1


@pytest.mark.asyncio
async def test_scenario_2_customer_does_not_answer(db_session: AsyncSession) -> None:
    """Scenario 2: Unanswered call records unanswered outcome and ends."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="002")
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo)

    result = await graph.ainvoke(_base_state(customer, visit, ""))
    assert result["call_status"] == "unanswered"

    call_row = (
        await db_session.execute(
            select(CallResponse).where(CallResponse.visit_id == visit.id)
        )
    ).scalar_one()
    assert call_row.outcome == "unanswered"
    assert len(mongo["call_transcripts"].docs) == 1


@pytest.mark.asyncio
async def test_scenario_3_presses_1_then_not_home(db_session: AsyncSession) -> None:
    """Scenario 3: Customer presses 1 then says they will not be home -> reschedule."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="003")
    tech = Technician(
        name="Tech 003",
        phone="+91-90000-77003",
        specialty="AC",
        service_zone="Delhi",
    )
    db_session.add(tech)
    await db_session.flush()
    await assign_visit_to_technician(
        db_session,
        visit_id=visit.id,
        technician_id=tech.id,
        assigned_date=visit.scheduled_date,
        time_slot=TimeSlot.MORNING,
    )

    llm = _FakeLLM(
        DetailExtractionResult(
            will_not_be_home=True,
            preferred_time_slot=None,
            language_detected="en",
        )
    )
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(
        _base_state(customer, visit, "1, actually sorry I will not be home tomorrow.")
    )
    assert result["decision"] == "reschedule_required"
    assert visit.status == VisitStatus.RESCHEDULE_REQUIRED.value

    active_assignments = (
        await db_session.execute(
            select(ScheduleAssignment).where(
                ScheduleAssignment.visit_id == visit.id,
                ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
            )
        )
    ).scalars().all()
    assert active_assignments == []


@pytest.mark.asyncio
async def test_scenario_4_unclear_time_after_lunch_maybe(
    db_session: AsyncSession,
) -> None:
    """Scenario 4: Ambiguous time ('after lunch, maybe') must not auto-book."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="004")
    llm = _FakeLLM(
        DetailExtractionResult(
            preferred_time_slot=None,
            is_time_ambiguous=True,
            language_detected="en",
            follow_up_question="Could you confirm 12:00-15:00 or 15:00-18:00?",
        )
    )
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(
        _base_state(customer, visit, "3 Come sometime after lunch, maybe.")
    )
    assert result["decision"] == "clarify_time_slot"
    assert result["human_review_required"] is True
    assert result["assigned_technician_id"] is None


@pytest.mark.asyncio
async def test_scenario_5_requests_full_time_slot(db_session: AsyncSession) -> None:
    """Scenario 5: Requesting a slot where all active technicians are booked escalates."""
    tomorrow = date.today() + timedelta(days=1)

    # Mark any existing seeded active technicians busy in AFTERNOON on tomorrow
    existing_techs = (
        await db_session.execute(
            select(Technician).where(Technician.is_active.is_(True))
        )
    ).scalars().all()
    if not existing_techs:
        t = Technician(
            name="Solo Tech",
            phone="+91-90000-77005",
            specialty="AC",
            service_zone="Delhi",
        )
        db_session.add(t)
        await db_session.flush()
        existing_techs = [t]

    for idx, tech in enumerate(existing_techs):
        already_busy = (
            await db_session.execute(
                select(ScheduleAssignment).where(
                    ScheduleAssignment.technician_id == tech.id,
                    ScheduleAssignment.assigned_date == tomorrow,
                    ScheduleAssignment.time_slot == TimeSlot.AFTERNOON.value,
                    ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        if already_busy is None:
            _, v_fill = await _create_customer_and_visit(
                db_session, suffix=f"5{idx}", slot=TimeSlot.AFTERNOON
            )
            await assign_visit_to_technician(
                db_session,
                visit_id=v_fill.id,
                technician_id=tech.id,
                assigned_date=tomorrow,
                time_slot=TimeSlot.AFTERNOON,
            )

    customer, visit = await _create_customer_and_visit(
        db_session, suffix="005", slot=TimeSlot.MORNING
    )
    llm = _FakeLLM(
        DetailExtractionResult(
            preferred_time_slot="12:00-15:00",
            language_detected="en",
        )
    )
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(
        _base_state(customer, visit, "3 Please move me to 12:00-15:00.")
    )
    assert result["decision"] == "slot_full"
    assert result["human_review_required"] is True
    assert result["assigned_technician_id"] is None


@pytest.mark.asyncio
async def test_scenario_6_burning_smell_hindi_urgent_escalation(
    db_session: AsyncSession,
) -> None:
    """Scenario 6: Burning smell (Hindi/English) triggers urgent human escalation."""
    customer, visit = await _create_customer_and_visit(
        db_session, suffix="006", language="hi"
    )
    llm = _FakeLLM(
        DetailExtractionResult(
            appliance_type="Microwave Oven",
            appliance_issue="Jalne ki smell aa rahi hai",
            burning_smell_detected=True,
            language_detected="hi",
        )
    )
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(
        _base_state(customer, visit, "1 Microwave se jalne ki smell aa rahi hai")
    )
    assert result["urgency_level"] == "urgent"
    assert result["decision"] == "escalate_urgent"
    assert result["human_review_required"] is True
    assert visit.is_urgent is True
    assert visit.status == VisitStatus.ESCALATED.value


@pytest.mark.asyncio
async def test_scenario_7_unknown_repair_cost_rag_escalation(
    db_session: AsyncSession,
) -> None:
    """Scenario 7: Unknown repair cost does not invent pricing and escalates."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="007")
    llm = _FakeLLM(
        DetailExtractionResult(
            appliance_type="Imported Dishwasher",
            price_inquiry="What is the cost of an imported Bosch dishwasher inverter board?",
            language_detected="en",
        )
    )
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(
        _base_state(
            customer,
            visit,
            "1 What is the cost of an imported Bosch dishwasher inverter board?",
        )
    )
    assert result["rag_context"]["found"] is False
    assert result["rag_context"]["escalate_to_human"] is True
    assert result["decision"] == "escalate_unknown_pricing"
    assert result["human_review_required"] is True

    # Also verify known KB pricing resolves cleanly without escalation.
    known = query_knowledge_base("How much does Split AC gas refill cost?")
    assert known["found"] is True
    assert known["escalate_to_human"] is False
    assert "2,400" in known["answer"]


@pytest.mark.asyncio
async def test_scenario_8_do_not_call_me_again(db_session: AsyncSession) -> None:
    """Scenario 8: 'Do not call me again' creates opt-out and blocks future calls."""
    customer, visit = await _create_customer_and_visit(db_session, suffix="008")
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo)

    result = await graph.ainvoke(
        _base_state(customer, visit, "Do not call me again.")
    )
    assert result["decision"] == "opted_out"
    assert customer.opted_out is True
    assert visit.status == VisitStatus.OPTED_OUT.value

    # Subsequent call attempt must be skipped.
    next_state = _base_state(customer, visit, "1")
    next_state["call_attempt"] = 2
    skipped = await graph.ainvoke(next_state)
    assert skipped["call_status"] == "already_opted_out"
    assert skipped["decision"] == "skip_opted_out"


@pytest.mark.asyncio
async def test_cancelled_visit_backfills_waiting_list(
    db_session: AsyncSession,
) -> None:
    """Pressing 2 cancels visit, releases assignment, and offers slot to waiting list."""
    isolated_date = date.today() + timedelta(days=25)
    customer, visit = await _create_customer_and_visit(db_session, suffix="009")
    visit.scheduled_date = isolated_date
    await db_session.flush()
    wl_customer = Customer(
        full_name="Waiter 009",
        phone="+91-90000-88010",
        address="Waiter Addr, Delhi",
    )
    db_session.add(wl_customer)
    await db_session.flush()
    wl_entry = WaitingListEntry(
        customer_id=wl_customer.id,
        appliance_type="Split AC",
        issue_description="Not cooling",
        requested_date=visit.scheduled_date,
        preferred_time_slot=visit.time_slot,
        priority=1,
        status=WaitingListStatus.WAITING.value,
    )
    db_session.add(wl_entry)
    await db_session.flush()

    llm = _FakeLLM(DetailExtractionResult(language_detected="en"))
    mongo = _FakeMongoDB()
    graph = build_shramii_graph(session=db_session, mongo_db=mongo, llm=llm)  # type: ignore[arg-type]

    result = await graph.ainvoke(_base_state(customer, visit, "2"))
    assert result["decision"] == "cancelled_and_backfilled"
    assert wl_entry.status == WaitingListStatus.ASSIGNED.value


def test_langsmith_trace_config_builder() -> None:
    """Trace config builds safely without exposing API keys."""
    enabled = configure_langsmith_env()
    assert isinstance(enabled, bool)
    cfg = build_trace_config(
        run_name="test-trace",
        customer_id=1,
        visit_id=1,
        scenario="unit_test",
    )
    assert cfg["run_name"] == "test-trace"
    assert cfg["metadata"]["scenario"] == "unit_test"
