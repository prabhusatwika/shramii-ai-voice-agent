"""Pydantic v2 request and response schemas for PostgreSQL entities."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    AssignmentStatus,
    CallOutcome,
    TimeSlot,
    VisitStatus,
    WaitingListStatus,
)


class CustomerBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=20)
    address: str = Field(..., min_length=5, max_length=255)
    landmark: str | None = Field(default=None, max_length=255)
    preferred_language: str = Field(default="en", pattern="^(en|hi|mixed)$")
    opted_out: bool = False


class CustomerCreate(CustomerBase):
    pass


class CustomerRead(CustomerBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TechnicianBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=20)
    specialty: str = Field(..., min_length=2, max_length=120)
    service_zone: str = Field(..., min_length=2, max_length=120)
    is_active: bool = True


class TechnicianCreate(TechnicianBase):
    pass


class TechnicianRead(TechnicianBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TechnicianAvailability(BaseModel):
    technician_id: int
    technician_name: str
    date: date
    booked_slots: list[TimeSlot] = Field(default_factory=list)
    available_slots: list[TimeSlot] = Field(default_factory=list)


class VisitBase(BaseModel):
    customer_id: int = Field(..., ge=1)
    appliance_type: str = Field(..., min_length=2, max_length=100)
    issue_description: str = Field(..., min_length=3, max_length=500)
    scheduled_date: date
    time_slot: TimeSlot
    status: VisitStatus = VisitStatus.PENDING
    escalation_reason: str | None = Field(default=None, max_length=255)
    is_urgent: bool = False


class VisitCreate(VisitBase):
    pass


class VisitRead(VisitBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WaitingListEntryBase(BaseModel):
    customer_id: int = Field(..., ge=1)
    appliance_type: str = Field(..., min_length=2, max_length=100)
    issue_description: str = Field(..., min_length=3, max_length=500)
    requested_date: date
    preferred_time_slot: TimeSlot | None = None
    priority: int = Field(default=1, ge=1, le=10)
    status: WaitingListStatus = WaitingListStatus.WAITING


class WaitingListEntryCreate(WaitingListEntryBase):
    pass


class WaitingListEntryRead(WaitingListEntryBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CallResponseBase(BaseModel):
    visit_id: int = Field(..., ge=1)
    customer_id: int = Field(..., ge=1)
    attempt_number: int = Field(default=1, ge=1)
    outcome: CallOutcome = CallOutcome.UNANSWERED
    key_pressed: str | None = Field(default=None, max_length=10)
    language_detected: str = Field(default="en", pattern="^(en|hi|mixed)$")
    notes: str | None = Field(default=None, max_length=500)


class CallResponseCreate(CallResponseBase):
    pass


class CallResponseRead(CallResponseBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScheduleAssignmentBase(BaseModel):
    visit_id: int = Field(..., ge=1)
    technician_id: int = Field(..., ge=1)
    assigned_date: date
    time_slot: TimeSlot
    status: AssignmentStatus = AssignmentStatus.ACTIVE


class ScheduleAssignmentCreate(ScheduleAssignmentBase):
    pass


class ScheduleAssignmentRead(ScheduleAssignmentBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
