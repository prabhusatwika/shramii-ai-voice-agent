"""PostgreSQL ORM models for the Shramii Voice AI Agent."""

from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import (
    AssignmentStatus,
    CallOutcome,
    VisitStatus,
    WaitingListStatus,
)


class Customer(TimestampMixin, Base):
    """Customer record including opt-out state."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    landmark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    visits: Mapped[list["Visit"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    waiting_list_entries: Mapped[list["WaitingListEntry"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    call_responses: Mapped[list["CallResponse"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class Technician(TimestampMixin, Base):
    """Service technician with specialty and zone."""

    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    specialty: Mapped[str] = mapped_column(String(120), nullable=False)
    service_zone: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    schedule_assignments: Mapped[list["ScheduleAssignment"]] = relationship(
        back_populates="technician", cascade="all, delete-orphan"
    )


class Visit(TimestampMixin, Base):
    """Scheduled home appliance repair visit."""

    __tablename__ = "visits"
    __table_args__ = (
        Index("ix_visits_date_status", "scheduled_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    appliance_type: Mapped[str] = mapped_column(String(100), nullable=False)
    issue_description: Mapped[str] = mapped_column(String(500), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    time_slot: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default=VisitStatus.PENDING.value, nullable=False, index=True
    )
    escalation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_urgent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="visits")
    call_responses: Mapped[list["CallResponse"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )
    schedule_assignments: Mapped[list["ScheduleAssignment"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )


class WaitingListEntry(TimestampMixin, Base):
    """Customer waiting list entry eligible for cancelled slot backfill."""

    __tablename__ = "waiting_list_entries"
    __table_args__ = (
        CheckConstraint("priority >= 1", name="ck_waiting_list_priority_positive"),
        Index("ix_waiting_list_date_status", "requested_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    appliance_type: Mapped[str] = mapped_column(String(100), nullable=False)
    issue_description: Mapped[str] = mapped_column(String(500), nullable=False)
    requested_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    preferred_time_slot: Mapped[str | None] = mapped_column(String(20), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=WaitingListStatus.WAITING.value, nullable=False, index=True
    )

    customer: Mapped["Customer"] = relationship(back_populates="waiting_list_entries")


class CallResponse(TimestampMixin, Base):
    """Append-only history of automated calling agent attempts and outcomes."""

    __tablename__ = "call_responses"
    __table_args__ = (
        UniqueConstraint("visit_id", "attempt_number", name="uq_call_visit_attempt"),
        CheckConstraint("attempt_number >= 1", name="ck_call_attempt_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    outcome: Mapped[str] = mapped_column(
        String(30), default=CallOutcome.UNANSWERED.value, nullable=False
    )
    key_pressed: Mapped[str | None] = mapped_column(String(10), nullable=True)
    language_detected: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    visit: Mapped["Visit"] = relationship(back_populates="call_responses")
    customer: Mapped["Customer"] = relationship(back_populates="call_responses")


class ScheduleAssignment(TimestampMixin, Base):
    """Technician-to-visit slot assignment with PostgreSQL partial unique indexes.

    Concurrency protection:
    - uq_active_visit_assignment prevents a visit from having >1 active assignment.
    - uq_active_technician_slot prevents a technician from having overlapping active
      assignments on the same date and time_slot.
    """

    __tablename__ = "schedule_assignments"
    __table_args__ = (
        Index(
            "uq_active_visit_assignment",
            "visit_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_active_technician_slot",
            "technician_id",
            "assigned_date",
            "time_slot",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    time_slot: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=AssignmentStatus.ACTIVE.value, nullable=False, index=True
    )

    visit: Mapped["Visit"] = relationship(back_populates="schedule_assignments")
    technician: Mapped["Technician"] = relationship(back_populates="schedule_assignments")
