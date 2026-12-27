"""Pydantic v2 request and response schemas for agent & human review APIs."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TimeSlot


class CallSimulationStartRequest(BaseModel):
    visit_id: int = Field(..., ge=1)
    initial_response: str = Field(default="", max_length=1000)
    call_attempt: int = Field(default=1, ge=1, le=10)


class KeypadInputRequest(BaseModel):
    key: str = Field(..., pattern="^[0-9]$", description="Single IVR keypad digit 0-9")
    follow_up_text: str | None = Field(default=None, max_length=500)
    call_attempt: int = Field(default=1, ge=1, le=10)


class CustomerReplyRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    call_attempt: int = Field(default=1, ge=1, le=10)


class WorkflowExecutionResponse(BaseModel):
    visit_id: int
    customer_id: int
    call_attempt: int
    call_status: str
    visit_status: str
    decision: str | None = None
    decision_reason: str | None = None
    assigned_technician_id: int | None = None
    human_review_required: bool = False
    urgency_level: str = "low"
    rag_context: dict[str, Any] = Field(default_factory=dict)
    extracted_details: dict[str, Any] = Field(default_factory=dict)
    transcript: list[dict[str, str]] = Field(default_factory=list)


class CallResponseSummary(BaseModel):
    id: int
    attempt_number: int
    outcome: str
    key_pressed: str | None = None
    language_detected: str
    notes: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkflowResultRead(BaseModel):
    visit_id: int
    customer_id: int
    customer_name: str
    appliance_type: str
    scheduled_date: date
    time_slot: str
    visit_status: str
    is_urgent: bool
    escalation_reason: str | None = None
    assigned_technician_id: int | None = None
    call_responses: list[CallResponseSummary] = Field(default_factory=list)
    latest_transcript: list[dict[str, Any]] = Field(default_factory=list)
    latest_extracted_details: dict[str, Any] | None = None
    decision_logs: list[dict[str, Any]] = Field(default_factory=list)


class HumanReviewCaseRead(BaseModel):
    visit_id: int
    customer_id: int
    customer_name: str
    phone: str
    appliance_type: str
    issue_description: str
    scheduled_date: date
    time_slot: str
    status: str
    is_urgent: bool
    escalation_reason: str | None = None
    updated_at: datetime


class HumanReviewResolveRequest(BaseModel):
    resolution: Literal["confirm", "reschedule", "cancel"]
    technician_id: int | None = Field(default=None, ge=1)
    time_slot: TimeSlot | None = None
    notes: str | None = Field(default=None, max_length=500)


class HumanReviewResolveResponse(BaseModel):
    visit_id: int
    status: str
    assigned_technician_id: int | None = None
    time_slot: str
    message: str
