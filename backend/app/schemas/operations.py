"""Pydantic schemas for dashboard summary, customers, and technician schedule."""

from datetime import date, datetime

from pydantic import BaseModel, Field


class TechnicianSlotRead(BaseModel):
    slot: str
    visit_id: int | None = None
    customer_name: str | None = None
    appliance_type: str | None = None
    status: str  # "booked" | "available"


class TechnicianScheduleRead(BaseModel):
    id: int
    name: str
    phone: str
    specialty: str
    service_zone: str
    is_active: bool
    assigned_count: int
    max_slots: int = 3
    slots: list[TechnicianSlotRead] = Field(default_factory=list)


class RecentActivityRead(BaseModel):
    id: str
    visit_id: int | None = None
    customer_name: str
    appliance: str
    agent: str
    action: str
    status: str
    timestamp: str


class DashboardSummaryRead(BaseModel):
    total_visits: int
    confirmed_visits: int
    pending_visits: int
    cancelled_visits: int
    reschedule_required_visits: int
    escalated_visits: int
    urgent_cases: int
    waiting_list_count: int
    technicians: list[TechnicianScheduleRead] = Field(default_factory=list)
    recent_activity: list[RecentActivityRead] = Field(default_factory=list)


class CustomerVisitSummaryRead(BaseModel):
    visit_id: int
    appliance_type: str
    issue_description: str
    scheduled_date: date
    time_slot: str
    status: str
    is_urgent: bool
    escalation_reason: str | None = None


class CustomerDirectoryItemRead(BaseModel):
    id: int
    full_name: str
    phone: str
    address: str
    landmark: str | None = None
    preferred_language: str
    opted_out: bool
    visits: list[CustomerVisitSummaryRead] = Field(default_factory=list)
    waiting_list_status: str | None = None


class UnassignedVisitRead(BaseModel):
    visit_id: int
    customer_name: str
    appliance_type: str
    scheduled_date: date
    time_slot: str
    status: str
    escalation_reason: str | None = None


class ScheduleOverviewRead(BaseModel):
    scheduled_date: date
    technicians: list[TechnicianScheduleRead] = Field(default_factory=list)
    cancelled_or_rescheduled: list[UnassignedVisitRead] = Field(default_factory=list)
    waiting_list_count: int
    generated_at: datetime
