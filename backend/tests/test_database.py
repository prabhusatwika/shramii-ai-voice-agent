"""Tests for PostgreSQL models, Pydantic schemas, constraints, and seed idempotency."""

from collections.abc import AsyncGenerator
from datetime import date, timedelta

import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.postgres import close_postgres_engine, get_postgres_engine
from app.models.entities import (
    CallResponse,
    Customer,
    Technician,
    Visit,
    WaitingListEntry,
)
from app.models.enums import (
    AssignmentStatus,
    CallOutcome,
    TimeSlot,
    VisitStatus,
    WaitingListStatus,
)
from app.schemas.domain import (
    CustomerCreate,
    ScheduleAssignmentCreate,
    VisitCreate,
    WaitingListEntryCreate,
)
from app.services.schedule_service import (
    assign_visit_to_technician,
    cancel_visit_and_release_assignment,
)
from scripts.seed_data import seed_database


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated async session wrapped in a rolled-back transaction."""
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


def test_pydantic_schema_validation() -> None:
    """Validate Pydantic v2 schemas accept valid data and reject invalid inputs."""
    customer = CustomerCreate(
        full_name="Test Customer",
        phone="+91-90000-99001",
        address="123 Test Street, Delhi",
        landmark="Near Metro",
        preferred_language="hi",
    )
    assert customer.preferred_language == "hi"

    with pytest.raises(ValidationError):
        CustomerCreate(
            full_name="Test Customer",
            phone="+91-90000-99001",
            address="123 Test Street, Delhi",
            preferred_language="fr",
        )

    visit = VisitCreate(
        customer_id=1,
        appliance_type="Split AC",
        issue_description="Not cooling",
        scheduled_date=date.today() + timedelta(days=1),
        time_slot=TimeSlot.MORNING,
    )
    assert visit.status == VisitStatus.PENDING

    wl = WaitingListEntryCreate(
        customer_id=1,
        appliance_type="RO Purifier",
        issue_description="Leakage",
        requested_date=date.today() + timedelta(days=1),
        priority=1,
    )
    assert wl.status == WaitingListStatus.WAITING

    assignment = ScheduleAssignmentCreate(
        visit_id=1,
        technician_id=1,
        assigned_date=date.today() + timedelta(days=1),
        time_slot=TimeSlot.AFTERNOON,
    )
    assert assignment.status == AssignmentStatus.ACTIVE


@pytest.mark.asyncio
async def test_model_creation_and_relationships(db_session: AsyncSession) -> None:
    """Verify ORM model persistence and relationships in an isolated transaction."""
    tomorrow = date.today() + timedelta(days=1)

    customer = Customer(
        full_name="Iso Customer",
        phone="+91-90000-99002",
        address="Plot 10, Sector 15, Noida",
        preferred_language="en",
    )
    tech = Technician(
        name="Iso Tech",
        phone="+91-90000-99003",
        specialty="AC",
        service_zone="Noida",
    )
    db_session.add_all([customer, tech])
    await db_session.flush()

    visit = Visit(
        customer_id=customer.id,
        appliance_type="Split AC",
        issue_description="Gas refill check",
        scheduled_date=tomorrow,
        time_slot=TimeSlot.MORNING.value,
        status=VisitStatus.CONFIRMED.value,
    )
    db_session.add(visit)
    await db_session.flush()

    call_resp = CallResponse(
        visit_id=visit.id,
        customer_id=customer.id,
        attempt_number=1,
        outcome=CallOutcome.CONFIRMED.value,
        key_pressed="1",
    )
    wl_entry = WaitingListEntry(
        customer_id=customer.id,
        appliance_type="Microwave",
        issue_description="Sparking inside",
        requested_date=tomorrow,
        priority=1,
    )
    db_session.add_all([call_resp, wl_entry])
    await db_session.flush()

    assignment = await assign_visit_to_technician(
        db_session,
        visit_id=visit.id,
        technician_id=tech.id,
        assigned_date=tomorrow,
        time_slot=TimeSlot.MORNING,
    )
    assert assignment.id is not None
    assert visit.customer_id == customer.id
    assert call_resp.visit_id == visit.id


@pytest.mark.asyncio
async def test_duplicate_visit_assignment_prevented(db_session: AsyncSession) -> None:
    """A visit cannot be actively assigned to two technicians simultaneously."""
    tomorrow = date.today() + timedelta(days=1)

    customer = Customer(
        full_name="Dup Visit Customer",
        phone="+91-90000-99004",
        address="Plot 22, Dwarka, Delhi",
    )
    tech_a = Technician(
        name="Tech A",
        phone="+91-90000-99005",
        specialty="AC",
        service_zone="West",
    )
    tech_b = Technician(
        name="Tech B",
        phone="+91-90000-99006",
        specialty="AC",
        service_zone="West",
    )
    db_session.add_all([customer, tech_a, tech_b])
    await db_session.flush()

    visit = Visit(
        customer_id=customer.id,
        appliance_type="AC",
        issue_description="Cooling issue",
        scheduled_date=tomorrow,
        time_slot=TimeSlot.MORNING.value,
    )
    db_session.add(visit)
    await db_session.flush()

    await assign_visit_to_technician(
        db_session,
        visit_id=visit.id,
        technician_id=tech_a.id,
        assigned_date=tomorrow,
        time_slot=TimeSlot.MORNING,
    )

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await assign_visit_to_technician(
                db_session,
                visit_id=visit.id,
                technician_id=tech_b.id,
                assigned_date=tomorrow,
                time_slot=TimeSlot.MORNING,
            )


@pytest.mark.asyncio
async def test_technician_overlapping_slot_prevented(db_session: AsyncSession) -> None:
    """A technician cannot hold two active assignments in the same date and slot."""
    tomorrow = date.today() + timedelta(days=1)

    c1 = Customer(
        full_name="Overlap C1",
        phone="+91-90000-99007",
        address="Addr 1, Delhi",
    )
    c2 = Customer(
        full_name="Overlap C2",
        phone="+91-90000-99008",
        address="Addr 2, Delhi",
    )
    tech = Technician(
        name="Overlap Tech",
        phone="+91-90000-99009",
        specialty="Washer",
        service_zone="South",
    )
    db_session.add_all([c1, c2, tech])
    await db_session.flush()

    v1 = Visit(
        customer_id=c1.id,
        appliance_type="Washer",
        issue_description="Drain error",
        scheduled_date=tomorrow,
        time_slot=TimeSlot.AFTERNOON.value,
    )
    v2 = Visit(
        customer_id=c2.id,
        appliance_type="Washer",
        issue_description="Spin error",
        scheduled_date=tomorrow,
        time_slot=TimeSlot.AFTERNOON.value,
    )
    db_session.add_all([v1, v2])
    await db_session.flush()

    await assign_visit_to_technician(
        db_session,
        visit_id=v1.id,
        technician_id=tech.id,
        assigned_date=tomorrow,
        time_slot=TimeSlot.AFTERNOON,
    )

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await assign_visit_to_technician(
                db_session,
                visit_id=v2.id,
                technician_id=tech.id,
                assigned_date=tomorrow,
                time_slot=TimeSlot.AFTERNOON,
            )

    # Cancelling v1 releases the active slot so v2 can now be assigned safely.
    await cancel_visit_and_release_assignment(db_session, visit_id=v1.id)
    reassigned = await assign_visit_to_technician(
        db_session,
        visit_id=v2.id,
        technician_id=tech.id,
        assigned_date=tomorrow,
        time_slot=TimeSlot.AFTERNOON,
    )
    assert reassigned.status == AssignmentStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_seed_script_idempotency(db_session: AsyncSession) -> None:
    """Running seed_database twice for an isolated date creates zero duplicates."""
    isolated_date = date.today() + timedelta(days=30)

    first = await seed_database(db_session, target_date=isolated_date)
    assert first["visits_created"] == 10
    assert first["waiting_list_created"] == 4

    second = await seed_database(db_session, target_date=isolated_date)
    assert second == {
        "technicians_created": 0,
        "customers_created": 0,
        "visits_created": 0,
        "assignments_created": 0,
        "call_responses_created": 0,
        "waiting_list_created": 0,
    }
