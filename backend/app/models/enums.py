"""Domain enums shared across models and schemas."""

from enum import StrEnum


class TimeSlot(StrEnum):
    MORNING = "09:00-12:00"
    AFTERNOON = "12:00-15:00"
    EVENING = "15:00-18:00"


class VisitStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    RESCHEDULE_REQUIRED = "reschedule_required"
    UNANSWERED = "unanswered"
    ESCALATED = "escalated"
    OPTED_OUT = "opted_out"


class WaitingListStatus(StrEnum):
    WAITING = "waiting"
    ASSIGNED = "assigned"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class CallOutcome(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    INVALID_KEY = "invalid_key"
    UNANSWERED = "unanswered"
    OPTED_OUT = "opted_out"
    ESCALATED = "escalated"


class AssignmentStatus(StrEnum):
    ACTIVE = "active"
    REASSIGNED = "reassigned"
    CANCELLED = "cancelled"
