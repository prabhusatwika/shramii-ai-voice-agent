"""MongoDB collection definitions, document schemas, and index setup."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.db.mongodb import get_mongo_database

CALL_TRANSCRIPTS_COLLECTION = "call_transcripts"
EXTRACTED_CALL_DETAILS_COLLECTION = "extracted_call_details"
AGENT_DECISION_LOGS_COLLECTION = "agent_decision_logs"


class TranscriptTurn(BaseModel):
    """Single conversational turn in a simulated or live call."""

    speaker: str = Field(..., min_length=1, max_length=30)
    text: str = Field(..., min_length=1)
    language: str = Field(default="en", max_length=20)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CallTranscriptDoc(BaseModel):
    """Document schema for call_transcripts collection."""

    visit_id: int
    customer_id: int
    attempt_number: int = Field(default=1, ge=1)
    language: str = Field(default="en")
    turns: list[TranscriptTurn] = Field(default_factory=list)
    outcome: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ExtractedCallDetailsDoc(BaseModel):
    """Document schema for extracted_call_details collection."""

    visit_id: int
    customer_id: int
    appliance_type: str | None = None
    problem_description: str | None = None
    address_landmark: str | None = None
    preferred_time_slot: str | None = None
    language_detected: str = Field(default="en")
    burning_smell_detected: bool = False
    opt_out_requested: bool = False
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    raw_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgentDecisionLogDoc(BaseModel):
    """Document schema for agent_decision_logs collection."""

    visit_id: int | None = None
    customer_id: int | None = None
    agent_name: str = Field(..., min_length=1, max_length=60)
    decision_type: str = Field(..., min_length=1, max_length=60)
    summary: str = Field(..., min_length=1)
    rule_triggered: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


async def ensure_mongo_indexes() -> None:
    """Create non-destructive indexes for MongoDB collections."""
    db = get_mongo_database()

    await db[CALL_TRANSCRIPTS_COLLECTION].create_indexes(
        [
            IndexModel([("visit_id", ASCENDING), ("attempt_number", ASCENDING)]),
            IndexModel([("customer_id", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ]
    )
    await db[EXTRACTED_CALL_DETAILS_COLLECTION].create_indexes(
        [
            IndexModel([("visit_id", ASCENDING)]),
            IndexModel([("customer_id", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ]
    )
    await db[AGENT_DECISION_LOGS_COLLECTION].create_indexes(
        [
            IndexModel([("visit_id", ASCENDING)]),
            IndexModel([("agent_name", ASCENDING), ("decision_type", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ]
    )
