"""Strongly typed LangGraph state and structured extraction schemas."""

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


class DetailExtractionResult(BaseModel):
    """Pydantic structured output contract for the Detail Agent."""

    appliance_type: str | None = Field(
        default=None, description="Appliance category if explicitly mentioned"
    )
    appliance_issue: str | None = Field(
        default=None, description="Problem description if explicitly stated"
    )
    address_landmark: str | None = Field(
        default=None, description="Nearby landmark if explicitly stated"
    )
    preferred_time_slot: Literal["09:00-12:00", "12:00-15:00", "15:00-18:00"] | None = Field(
        default=None,
        description="Exact normalized slot ONLY when unambiguous; otherwise None",
    )
    is_time_ambiguous: bool = Field(
        default=False,
        description="True when customer gives vague timing like 'after lunch, maybe'",
    )
    will_not_be_home: bool = Field(
        default=False,
        description="True if customer says they will not be home during the scheduled time",
    )
    burning_smell_detected: bool = Field(
        default=False,
        description="True if customer reports burning smell, smoke, or sparks",
    )
    do_not_call_requested: bool = Field(
        default=False,
        description="True if customer says 'do not call me again' or opts out",
    )
    price_inquiry: str | None = Field(
        default=None,
        description="Specific repair cost or policy question asked by the customer",
    )
    language_detected: Literal["en", "hi", "mixed"] = Field(default="en")
    follow_up_question: str | None = Field(
        default=None,
        description="Clarifying question if required details are missing or ambiguous",
    )


class ShramiiAgentState(TypedDict):
    """Shared state passed across Calling, Detail, and Decision LangGraph nodes."""

    customer_id: int
    visit_id: int
    call_status: str
    customer_response: str
    call_attempt: int
    appliance_issue: str | None
    address_landmark: str | None
    preferred_time_slot: str | None
    extracted_details: dict[str, Any]
    urgency_level: Literal["low", "medium", "urgent"]
    rag_context: dict[str, Any]
    decision: str | None
    decision_reason: str | None
    assigned_technician_id: int | None
    human_review_required: bool
    errors: list[str]
    transcript: list[dict[str, str]]
