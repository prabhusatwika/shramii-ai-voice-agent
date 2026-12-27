"""Transactional schedule assignment helpers with row-level locking."""

from datetime import date

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import ScheduleAssignment, Technician, Visit
from app.models.enums import AssignmentStatus, TimeSlot, VisitStatus


async def assign_visit_to_technician(
    session: AsyncSession,
    *,
    visit_id: int,
    technician_id: int,
    assigned_date: date,
    time_slot: TimeSlot,
) -> ScheduleAssignment:
    """Assign a visit to a technician inside an active transaction using row locks."""
    # Lock the technician and visit rows to serialize concurrent schedule updates.
    tech = (
        await session.execute(
            select(Technician)
            .where(Technician.id == technician_id)
            .with_for_update()
        )
    ).scalar_one()
    if not tech.is_active:
        raise ValueError("Technician is inactive")

    visit = (
        await session.execute(
            select(Visit).where(Visit.id == visit_id).with_for_update()
        )
    ).scalar_one()
    if visit.status == VisitStatus.CANCELLED.value:
        raise ValueError("Cannot assign a cancelled visit")

    assignment = ScheduleAssignment(
        visit_id=visit.id,
        technician_id=tech.id,
        assigned_date=assigned_date,
        time_slot=time_slot.value,
        status=AssignmentStatus.ACTIVE.value,
    )
    session.add(assignment)
    await session.flush()
    return assignment


async def cancel_visit_and_release_assignment(
    session: AsyncSession,
    *,
    visit_id: int,
) -> Visit:
    """Cancel a visit and deactivate any active schedule assignments transactionally."""
    visit = (
        await session.execute(
            select(Visit).where(Visit.id == visit_id).with_for_update()
        )
    ).scalar_one()
    visit.status = VisitStatus.CANCELLED.value

    await session.execute(
        update(ScheduleAssignment)
        .where(
            ScheduleAssignment.visit_id == visit_id,
            ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
        )
        .values(status=AssignmentStatus.CANCELLED.value)
    )
    await session.flush()
    return visit
