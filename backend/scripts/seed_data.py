"""Idempotent mock seed script for Shramii Voice AI Agent (Phase 3A)."""

import asyncio
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.mongo_collections import ensure_mongo_indexes
from app.db.mongodb import close_mongo_client
from app.db.postgres import close_postgres_engine, get_session_factory
from app.models.entities import (
    CallResponse,
    Customer,
    ScheduleAssignment,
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

TECHNICIAN_SEED = [
    {
        "name": "Rajesh Kumar",
        "phone": "+91-90000-00301",
        "specialty": "AC & Refrigeration",
        "service_zone": "South & Central",
    },
    {
        "name": "Amit Sharma",
        "phone": "+91-90000-00302",
        "specialty": "Washing Machine & RO",
        "service_zone": "East & Noida",
    },
    {
        "name": "Vikram Patel",
        "phone": "+91-90000-00303",
        "specialty": "Microwave & Kitchen",
        "service_zone": "West & Gurgaon",
    },
]

APPOINTMENT_CUSTOMERS_SEED = [
    {
        "full_name": "Rohan Mehta",
        "phone": "+91-90000-00101",
        "address": "B-24, Lajpat Nagar II, New Delhi",
        "landmark": "Near Central Market Metro Gate 1",
        "preferred_language": "en",
        "appliance_type": "Split AC (1.5 Ton)",
        "issue_description": "Low cooling and outdoor unit noise",
        "time_slot": TimeSlot.MORNING.value,
        "status": VisitStatus.CONFIRMED.value,
        "tech_phone": "+91-90000-00301",
        "call_outcome": CallOutcome.CONFIRMED.value,
        "key_pressed": "1",
    },
    {
        "full_name": "Anil Verma",
        "phone": "+91-90000-00102",
        "address": "C-108, Sector 18, Noida",
        "landmark": "Opposite Wave Mall",
        "preferred_language": "mixed",
        "appliance_type": "Front-Load Washing Machine",
        "issue_description": "Water not draining after spin cycle",
        "time_slot": TimeSlot.MORNING.value,
        "status": VisitStatus.CONFIRMED.value,
        "tech_phone": "+91-90000-00302",
        "call_outcome": CallOutcome.CONFIRMED.value,
        "key_pressed": "1",
    },
    {
        "full_name": "Sunita Devi",
        "phone": "+91-90000-00103",
        "address": "14/3, Rajouri Garden, New Delhi",
        "landmark": "Behind TDI Mall",
        "preferred_language": "hi",
        "appliance_type": "Microwave Oven",
        "issue_description": "Not heating food evenly",
        "time_slot": TimeSlot.MORNING.value,
        "status": VisitStatus.PENDING.value,
        "tech_phone": "+91-90000-00303",
        "call_outcome": None,
        "key_pressed": None,
    },
    {
        "full_name": "Vikash Gupta",
        "phone": "+91-90000-00104",
        "address": "D-42, Malviya Nagar, New Delhi",
        "landmark": "Near Geetanjali Enclave Park",
        "preferred_language": "en",
        "appliance_type": "Double-Door Refrigerator",
        "issue_description": "Freezer frosting excessively",
        "time_slot": TimeSlot.AFTERNOON.value,
        "status": VisitStatus.CONFIRMED.value,
        "tech_phone": "+91-90000-00301",
        "call_outcome": CallOutcome.CONFIRMED.value,
        "key_pressed": "1",
    },
    {
        "full_name": "Neha Kapoor",
        "phone": "+91-90000-00105",
        "address": "A-77, Indirapuram, Ghaziabad",
        "landmark": "Near Shipra Mall",
        "preferred_language": "en",
        "appliance_type": "RO Water Purifier",
        "issue_description": "Slow water flow and filter indicator blinking",
        "time_slot": TimeSlot.AFTERNOON.value,
        "status": VisitStatus.CONFIRMED.value,
        "tech_phone": "+91-90000-00302",
        "call_outcome": CallOutcome.CONFIRMED.value,
        "key_pressed": "1",
    },
    {
        "full_name": "Pooja Singh",
        "phone": "+91-90000-00106",
        "address": "Flat 402, DLF Phase 2, Gurgaon",
        "landmark": "Near Sikanderpur Metro Station",
        "preferred_language": "mixed",
        "appliance_type": "Kitchen Chimney",
        "issue_description": "Suction fan vibrating loudly",
        "time_slot": TimeSlot.AFTERNOON.value,
        "status": VisitStatus.CONFIRMED.value,
        "tech_phone": "+91-90000-00303",
        "call_outcome": CallOutcome.CONFIRMED.value,
        "key_pressed": "1",
    },
    {
        "full_name": "Karan Malhotra",
        "phone": "+91-90000-00107",
        "address": "E-19, Mayur Vihar Phase 1, New Delhi",
        "landmark": "Near Ahlcon Public School",
        "preferred_language": "en",
        "appliance_type": "RO Water Purifier",
        "issue_description": "TDS sensor calibration needed",
        "time_slot": TimeSlot.EVENING.value,
        "status": VisitStatus.CANCELLED.value,
        "tech_phone": None,
        "call_outcome": CallOutcome.CANCELLED.value,
        "key_pressed": "2",
    },
    {
        "full_name": "Meena Joshi",
        "phone": "+91-90000-00108",
        "address": "H-12, Vasundhara Enclave, New Delhi",
        "landmark": "Opposite Dharmshila Hospital",
        "preferred_language": "hi",
        "appliance_type": "Top-Load Washing Machine",
        "issue_description": "Lid lock error E2 on display",
        "time_slot": TimeSlot.EVENING.value,
        "status": VisitStatus.PENDING.value,
        "tech_phone": "+91-90000-00302",
        "call_outcome": CallOutcome.UNANSWERED.value,
        "key_pressed": None,
    },
    {
        "full_name": "Priya Nair",
        "phone": "+91-90000-00109",
        "address": "G-88, Saket, New Delhi",
        "landmark": "Near Select Citywalk",
        "preferred_language": "en",
        "appliance_type": "Window AC (1.5 Ton)",
        "issue_description": "Water dripping indoors",
        "time_slot": TimeSlot.EVENING.value,
        "status": VisitStatus.RESCHEDULE_REQUIRED.value,
        "tech_phone": None,
        "call_outcome": CallOutcome.RESCHEDULE_REQUESTED.value,
        "key_pressed": "3",
    },
    {
        "full_name": "Farhan Siddiqui",
        "phone": "+91-90000-00110",
        "address": "22-B, Janakpuri, New Delhi",
        "landmark": "Near District Centre",
        "preferred_language": "mixed",
        "appliance_type": "Inverter Split AC",
        "issue_description": "Compressor tripping after 15 minutes",
        "time_slot": TimeSlot.MORNING.value,
        "status": VisitStatus.RESCHEDULE_REQUIRED.value,
        "tech_phone": None,
        "call_outcome": CallOutcome.RESCHEDULE_REQUESTED.value,
        "key_pressed": "3",
    },
]

WAITING_LIST_SEED = [
    {
        "full_name": "Suresh Iyer",
        "phone": "+91-90000-00201",
        "address": "F-5, Kalkaji, New Delhi",
        "landmark": "Near Nehru Enclave Metro",
        "preferred_language": "en",
        "appliance_type": "Split AC (1.5 Ton)",
        "issue_description": "AC not turning on",
        "preferred_time_slot": TimeSlot.EVENING.value,
        "priority": 1,
    },
    {
        "full_name": "Kavita Rao",
        "phone": "+91-90000-00202",
        "address": "J-11, Sector 62, Noida",
        "landmark": "Near Symbiosis Campus",
        "preferred_language": "hi",
        "appliance_type": "RO Water Purifier",
        "issue_description": "Leaking pipe near storage tank",
        "preferred_time_slot": TimeSlot.AFTERNOON.value,
        "priority": 2,
    },
    {
        "full_name": "Deepak Yadav",
        "phone": "+91-90000-00203",
        "address": "K-30, Rohini Sector 9, New Delhi",
        "landmark": "Near Metro Walk",
        "preferred_language": "hi",
        "appliance_type": "Washing Machine",
        "issue_description": "Heavy vibration during spin",
        "preferred_time_slot": TimeSlot.MORNING.value,
        "priority": 3,
    },
    {
        "full_name": "Ananya Chatterjee",
        "phone": "+91-90000-00204",
        "address": "M-16, Sushant Lok 1, Gurgaon",
        "landmark": "Near Huda City Centre",
        "preferred_language": "en",
        "appliance_type": "Microwave Oven",
        "issue_description": "Touchpad buttons unresponsive",
        "preferred_time_slot": TimeSlot.EVENING.value,
        "priority": 4,
    },
]


async def seed_database(
    session: AsyncSession,
    *,
    target_date: date | None = None,
) -> dict[str, int]:
    """Idempotently populate technicians, customers, tomorrow visits, and waiting list."""
    tomorrow = target_date or (date.today() + timedelta(days=1))
    counts = {
        "technicians_created": 0,
        "customers_created": 0,
        "visits_created": 0,
        "assignments_created": 0,
        "call_responses_created": 0,
        "waiting_list_created": 0,
    }

    # 1. Seed Technicians
    tech_by_phone: dict[str, Technician] = {}
    for tech_data in TECHNICIAN_SEED:
        existing = (
            await session.execute(
                select(Technician).where(Technician.phone == tech_data["phone"])
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = Technician(**tech_data)
            session.add(existing)
            await session.flush()
            counts["technicians_created"] += 1
        tech_by_phone[existing.phone] = existing

    # 2. Seed 10 Customers, Visits, CallResponses, and active ScheduleAssignments
    for item in APPOINTMENT_CUSTOMERS_SEED:
        customer = (
            await session.execute(
                select(Customer).where(Customer.phone == item["phone"])
            )
        ).scalar_one_or_none()
        if customer is None:
            customer = Customer(
                full_name=item["full_name"],
                phone=item["phone"],
                address=item["address"],
                landmark=item["landmark"],
                preferred_language=item["preferred_language"],
            )
            session.add(customer)
            await session.flush()
            counts["customers_created"] += 1

        visit = (
            await session.execute(
                select(Visit).where(
                    Visit.customer_id == customer.id,
                    Visit.scheduled_date == tomorrow,
                    Visit.appliance_type == item["appliance_type"],
                )
            )
        ).scalar_one_or_none()
        if visit is None:
            visit = Visit(
                customer_id=customer.id,
                appliance_type=item["appliance_type"],
                issue_description=item["issue_description"],
                scheduled_date=tomorrow,
                time_slot=item["time_slot"],
                status=item["status"],
            )
            session.add(visit)
            await session.flush()
            counts["visits_created"] += 1

        if item["tech_phone"] is not None and visit.status != VisitStatus.CANCELLED.value:
            existing_assignment = (
                await session.execute(
                    select(ScheduleAssignment).where(
                        ScheduleAssignment.visit_id == visit.id,
                        ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
                    )
                )
            ).scalar_one_or_none()
            if existing_assignment is None:
                tech = tech_by_phone[item["tech_phone"]]
                session.add(
                    ScheduleAssignment(
                        visit_id=visit.id,
                        technician_id=tech.id,
                        assigned_date=tomorrow,
                        time_slot=visit.time_slot,
                        status=AssignmentStatus.ACTIVE.value,
                    )
                )
                await session.flush()
                counts["assignments_created"] += 1

        if item["call_outcome"] is not None:
            existing_call = (
                await session.execute(
                    select(CallResponse).where(
                        CallResponse.visit_id == visit.id,
                        CallResponse.attempt_number == 1,
                    )
                )
            ).scalar_one_or_none()
            if existing_call is None:
                session.add(
                    CallResponse(
                        visit_id=visit.id,
                        customer_id=customer.id,
                        attempt_number=1,
                        outcome=item["call_outcome"],
                        key_pressed=item["key_pressed"],
                        language_detected=item["preferred_language"],
                        notes="Initial seeded call response",
                    )
                )
                await session.flush()
                counts["call_responses_created"] += 1

    # 3. Seed 4 Waiting List Customers & Entries
    for wl in WAITING_LIST_SEED:
        customer = (
            await session.execute(
                select(Customer).where(Customer.phone == wl["phone"])
            )
        ).scalar_one_or_none()
        if customer is None:
            customer = Customer(
                full_name=wl["full_name"],
                phone=wl["phone"],
                address=wl["address"],
                landmark=wl["landmark"],
                preferred_language=wl["preferred_language"],
            )
            session.add(customer)
            await session.flush()
            counts["customers_created"] += 1

        entry = (
            await session.execute(
                select(WaitingListEntry).where(
                    WaitingListEntry.customer_id == customer.id,
                    WaitingListEntry.requested_date == tomorrow,
                )
            )
        ).scalar_one_or_none()
        if entry is None:
            session.add(
                WaitingListEntry(
                    customer_id=customer.id,
                    appliance_type=wl["appliance_type"],
                    issue_description=wl["issue_description"],
                    requested_date=tomorrow,
                    preferred_time_slot=wl["preferred_time_slot"],
                    priority=wl["priority"],
                    status=WaitingListStatus.WAITING.value,
                )
            )
            await session.flush()
            counts["waiting_list_created"] += 1

    return counts


async def main() -> None:
    factory = get_session_factory()
    async with factory() as session, session.begin():
        counts = await seed_database(session)
    await ensure_mongo_indexes()
    await close_mongo_client()
    await close_postgres_engine()
    print("Seed completed:", counts)


if __name__ == "__main__":
    asyncio.run(main())
