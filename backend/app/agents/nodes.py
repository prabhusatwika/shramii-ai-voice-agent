"""Calling, Detail, Decision, and Human Review LangGraph nodes."""

import logging
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import get_groq_llm
from app.agents.state import DetailExtractionResult, ShramiiAgentState
from app.db.mongo_collections import (
    AGENT_DECISION_LOGS_COLLECTION,
    CALL_TRANSCRIPTS_COLLECTION,
    EXTRACTED_CALL_DETAILS_COLLECTION,
    AgentDecisionLogDoc,
    CallTranscriptDoc,
    ExtractedCallDetailsDoc,
    TranscriptTurn,
)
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
from app.rag.knowledge_base import query_knowledge_base
from app.services.schedule_service import (
    assign_visit_to_technician,
    cancel_visit_and_release_assignment,
)

logger = logging.getLogger(__name__)

_DETAIL_SYSTEM_PROMPT = """You are the Detail Agent for Shramii, an Indian home appliance repair service.
Customers may reply in English, Hindi (Devanagari or Romanized Hinglish), or a mix.
Extract ONLY facts explicitly stated by the customer. NEVER invent missing details.

Rules:
- Normalized time slots are ONLY: "09:00-12:00", "12:00-15:00", "15:00-18:00".
- If timing is vague (e.g. "after lunch, maybe", "kabhi bhi", "sometime later"), set preferred_time_slot=None and is_time_ambiguous=True.
- If customer says they will not be home (even if they pressed 1 earlier), set will_not_be_home=True.
- If customer mentions burning smell, smoke, sparks, or "jalne ki smell", set burning_smell_detected=True.
- If customer says "do not call me again" or "call mat karo", set do_not_call_requested=True.
- If customer asks for a repair cost/price/charge, set price_inquiry to their question.
- If required details (issue, landmark, or clear slot) are missing, provide a polite follow_up_question.
"""


def _extract_latest_ivr_key(text: str) -> str | None:
    """Return the latest explicit IVR key digit (not numbers inside time ranges)."""
    stripped = text.strip()
    if re.fullmatch(r"[0-9]", stripped):
        return stripped
    explicit = re.findall(r"(?:^|press\s+|key\s+)([0-9])\b", stripped, flags=re.IGNORECASE)
    return explicit[-1] if explicit else None


def _is_do_not_call(text: str) -> bool:
    lowered = text.lower()
    return any(
        phrase in lowered
        for phrase in (
            "do not call me again",
            "don't call me again",
            "stop calling",
            "do not call",
            "call mat karo",
            "dubara call mat",
        )
    )


async def _safe_mongo_insert(mongo_db: Any, collection: str, doc: dict[str, Any]) -> None:
    """Insert into MongoDB if available without crashing unit tests if unreachable."""
    if mongo_db is None:
        return
    try:
        await mongo_db[collection].insert_one(doc)
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB insert skipped (%s): %s", collection, type(exc).__name__)


async def calling_agent_node(
    state: ShramiiAgentState,
    *,
    session: AsyncSession,
    mongo_db: Any = None,
) -> dict[str, Any]:
    """Handle IVR key presses, unanswered calls, mind changes, and do_not_call checks."""
    customer = (
        await session.execute(
            select(Customer).where(Customer.id == state["customer_id"])
        )
    ).scalar_one()

    transcript = list(state.get("transcript", []))

    if customer.opted_out:
        transcript.append(
            {
                "speaker": "system",
                "text": "Outbound call skipped: customer is marked do_not_call.",
            }
        )
        return {
            "call_status": "already_opted_out",
            "decision": "skip_opted_out",
            "decision_reason": "Customer is marked do_not_call; outbound call skipped.",
            "human_review_required": False,
            "transcript": transcript,
        }

    raw_response = (state.get("customer_response") or "").strip()
    attempt = state.get("call_attempt", 1)

    if raw_response:
        transcript.append({"speaker": "customer", "text": raw_response})

    if _is_do_not_call(raw_response):
        call_status = "opt_out_requested"
        outcome = CallOutcome.OPTED_OUT.value
        key_pressed = None
        reply = "Understood. We will mark your number as do-not-call and will not call again."
    elif not raw_response or raw_response.lower() in {"no_answer", "unanswered", "missed"}:
        call_status = "unanswered"
        outcome = CallOutcome.UNANSWERED.value
        key_pressed = None
        reply = "Customer did not answer. Queued for retry."
    elif raw_response.lower() == "answered":
        call_status = "answered"
        outcome = CallOutcome.CONFIRMED.value
        key_pressed = None
        reply = "Call answered. Press 1 to confirm, 2 to cancel, or 3 to reschedule."
    else:
        latest_key = _extract_latest_ivr_key(raw_response)
        # Follow latest explicit intent if customer changed their mind after pressing a key.
        lowered = raw_response.lower()
        if any(
            phrase in lowered
            for phrase in ("not be home", "won't be home", "nahi rahunga", "ghar par nahi")
        ):
            call_status = "reschedule_requested"
            outcome = CallOutcome.RESCHEDULE_REQUESTED.value
            key_pressed = latest_key
            reply = "Noted that you will not be home. Let us reschedule your visit."
        elif latest_key == "1":
            call_status = "confirmed"
            outcome = CallOutcome.CONFIRMED.value
            key_pressed = "1"
            reply = "Thank you for confirming. Please share any issue details or landmark."
        elif latest_key == "2":
            call_status = "cancelled"
            outcome = CallOutcome.CANCELLED.value
            key_pressed = "2"
            reply = "Your appointment cancellation has been noted."
        elif latest_key == "3":
            call_status = "reschedule_requested"
            outcome = CallOutcome.RESCHEDULE_REQUESTED.value
            key_pressed = "3"
            reply = "Please share your preferred time slot and any updated details."
        elif latest_key is not None:
            call_status = "invalid_key"
            outcome = CallOutcome.INVALID_KEY.value
            key_pressed = latest_key
            reply = "Invalid key pressed. Please press 1 to confirm, 2 to cancel, or 3 to reschedule."
        else:
            # Natural-language reply without an IVR digit goes to Detail Agent.
            call_status = "in_conversation"
            outcome = CallOutcome.CONFIRMED.value
            key_pressed = None
            reply = "Thank you, connecting your response to our detail assistant."

    transcript.append({"speaker": "calling_agent", "text": reply})

    existing_call = (
        await session.execute(
            select(CallResponse).where(
                CallResponse.visit_id == state["visit_id"],
                CallResponse.attempt_number == attempt,
            )
        )
    ).scalar_one_or_none()
    if existing_call is None:
        session.add(
            CallResponse(
                visit_id=state["visit_id"],
                customer_id=state["customer_id"],
                attempt_number=attempt,
                outcome=outcome,
                key_pressed=key_pressed,
                language_detected=customer.preferred_language,
                notes=raw_response[:500] if raw_response else "No answer",
            )
        )
    else:
        existing_call.outcome = outcome
        existing_call.key_pressed = key_pressed
        existing_call.notes = raw_response[:500] if raw_response else "No answer"
    await session.flush()

    doc = CallTranscriptDoc(
        visit_id=state["visit_id"],
        customer_id=state["customer_id"],
        attempt_number=attempt,
        language=customer.preferred_language,
        turns=[
            TranscriptTurn(speaker=t["speaker"], text=t["text"])
            for t in transcript
        ],
        outcome=outcome,
    )
    await _safe_mongo_insert(
        mongo_db, CALL_TRANSCRIPTS_COLLECTION, doc.model_dump()
    )

    return {
        "call_status": call_status,
        "transcript": transcript,
    }


async def detail_agent_node(
    state: ShramiiAgentState,
    *,
    llm: BaseChatModel | None = None,
    mongo_db: Any = None,
) -> dict[str, Any]:
    """Extract structured details (English/Hindi) and query local RAG if needed."""
    model = llm or get_groq_llm()
    structured_llm = model.with_structured_output(DetailExtractionResult)

    raw_response = state.get("customer_response", "")
    extracted: DetailExtractionResult = await structured_llm.ainvoke(
        [
            SystemMessage(content=_DETAIL_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Call status: {state.get('call_status')}\n"
                    f"Customer message: {raw_response}\n"
                    f"Existing issue: {state.get('appliance_issue')}\n"
                    f"Existing landmark: {state.get('address_landmark')}"
                )
            ),
        ]
    )

    rag_context: dict[str, Any] = dict(state.get("rag_context", {}))
    if extracted.price_inquiry:
        rag_context = query_knowledge_base(extracted.price_inquiry)

    urgency: str = state.get("urgency_level", "low")
    if extracted.burning_smell_detected:
        urgency = "urgent"
    elif rag_context.get("escalate_to_human") or extracted.is_time_ambiguous:
        urgency = "medium"

    transcript = list(state.get("transcript", []))
    if extracted.follow_up_question:
        transcript.append(
            {"speaker": "detail_agent", "text": extracted.follow_up_question}
        )
    if rag_context.get("answer"):
        transcript.append(
            {"speaker": "rag_assistant", "text": rag_context["answer"]}
        )

    doc = ExtractedCallDetailsDoc(
        visit_id=state["visit_id"],
        customer_id=state["customer_id"],
        appliance_type=extracted.appliance_type,
        problem_description=extracted.appliance_issue,
        address_landmark=extracted.address_landmark,
        preferred_time_slot=extracted.preferred_time_slot,
        language_detected=extracted.language_detected,
        burning_smell_detected=extracted.burning_smell_detected,
        opt_out_requested=extracted.do_not_call_requested,
        raw_payload=extracted.model_dump(),
    )
    await _safe_mongo_insert(
        mongo_db, EXTRACTED_CALL_DETAILS_COLLECTION, doc.model_dump()
    )

    return {
        "appliance_issue": extracted.appliance_issue or state.get("appliance_issue"),
        "address_landmark": extracted.address_landmark or state.get("address_landmark"),
        "preferred_time_slot": (
            None
            if (extracted.is_time_ambiguous or (extracted.will_not_be_home and not extracted.preferred_time_slot))
            else (extracted.preferred_time_slot or state.get("preferred_time_slot"))
        ),
        "extracted_details": extracted.model_dump(),
        "urgency_level": urgency,
        "rag_context": rag_context,
        "transcript": transcript,
    }


async def _find_available_technician(
    session: AsyncSession,
    *,
    target_date: date,
    slot: str,
) -> Technician | None:
    """Return an active technician with no active assignment in target_date + slot."""
    busy_subq = select(ScheduleAssignment.technician_id).where(
        ScheduleAssignment.assigned_date == target_date,
        ScheduleAssignment.time_slot == slot,
        ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
    )
    return (
        await session.execute(
            select(Technician)
            .where(Technician.is_active.is_(True), Technician.id.not_in(busy_subq))
            .order_by(Technician.id)
            .limit(1)
        )
    ).scalar_one_or_none()


async def decision_agent_node(
    state: ShramiiAgentState,
    *,
    session: AsyncSession,
    mongo_db: Any = None,
) -> dict[str, Any]:
    """Apply scheduling, waiting-list backfill, and escalation rules transactionally."""
    extracted = state.get("extracted_details") or {}
    rag_context = state.get("rag_context") or {}
    call_status = state.get("call_status", "")

    visit = (
        await session.execute(
            select(Visit).where(Visit.id == state["visit_id"]).with_for_update()
        )
    ).scalar_one()
    customer = (
        await session.execute(
            select(Customer).where(Customer.id == state["customer_id"]).with_for_update()
        )
    ).scalar_one()

    if state.get("address_landmark"):
        customer.landmark = state["address_landmark"]
    if state.get("appliance_issue"):
        visit.issue_description = state["appliance_issue"]

    decision = "pending"
    reason = "Pending further verification."
    human_review = False
    assigned_tech_id: int | None = None
    urgency = state.get("urgency_level", "low")

    # 1. Opt-out ("Do not call me again")
    if call_status == "opt_out_requested" or extracted.get("do_not_call_requested"):
        customer.opted_out = True
        await cancel_visit_and_release_assignment(session, visit_id=visit.id)
        visit.status = VisitStatus.OPTED_OUT.value
        decision = "opted_out"
        reason = "Customer requested do-not-call; opt-out recorded and active slot released."

    # 2. Urgent safety rule (burning smell)
    elif extracted.get("burning_smell_detected") or urgency == "urgent":
        urgency = "urgent"
        visit.is_urgent = True
        visit.status = VisitStatus.ESCALATED.value
        visit.escalation_reason = "Burning smell reported by customer."
        human_review = True
        decision = "escalate_urgent"
        reason = "Urgent human escalation triggered due to reported burning smell."

    # 3. Unknown repair pricing / unsupported RAG answer
    elif rag_context.get("escalate_to_human"):
        visit.status = VisitStatus.ESCALATED.value
        visit.escalation_reason = "Unknown repair cost or policy not in local KB."
        human_review = True
        decision = "escalate_unknown_pricing"
        reason = "Escalated to human review because requested pricing is unavailable in KB."

    # 4. Cancelled visit -> release slot & backfill from waiting list if available
    elif call_status == "cancelled":
        freed_slot = visit.time_slot
        freed_date = visit.scheduled_date
        await cancel_visit_and_release_assignment(session, visit_id=visit.id)
        waiting = (
            await session.execute(
                select(WaitingListEntry)
                .where(
                    WaitingListEntry.requested_date == freed_date,
                    WaitingListEntry.status == WaitingListStatus.WAITING.value,
                )
                .order_by(WaitingListEntry.priority.asc(), WaitingListEntry.id.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if waiting is not None:
            waiting.status = WaitingListStatus.ASSIGNED.value
            decision = "cancelled_and_backfilled"
            reason = (
                f"Visit cancelled; freed {freed_slot} slot offered to waiting list "
                f"customer #{waiting.customer_id}."
            )
        else:
            decision = "cancelled"
            reason = "Visit cancelled and active technician assignment released."

    # 5. Customer initially confirmed or replied, but says they will not be home
    elif extracted.get("will_not_be_home"):
        await cancel_visit_and_release_assignment(session, visit_id=visit.id)
        visit.status = VisitStatus.RESCHEDULE_REQUIRED.value
        new_slot = state.get("preferred_time_slot")
        if new_slot and not extracted.get("is_time_ambiguous"):
            tech = await _find_available_technician(
                session, target_date=visit.scheduled_date, slot=new_slot
            )
            if tech is not None:
                visit.time_slot = new_slot
                visit.status = VisitStatus.CONFIRMED.value
                await assign_visit_to_technician(
                    session,
                    visit_id=visit.id,
                    technician_id=tech.id,
                    assigned_date=visit.scheduled_date,
                    time_slot=TimeSlot(new_slot),
                )
                assigned_tech_id = tech.id
                decision = "rescheduled"
                reason = f"Customer not home; rescheduled to {new_slot} with technician #{tech.id}."
            else:
                human_review = True
                decision = "slot_full"
                reason = f"Customer not home and requested slot {new_slot} has no available technician."
        else:
            human_review = True
            decision = "reschedule_required"
            reason = "Customer will not be home; visit marked for rescheduling."

    # 6. Ambiguous / unclear preferred time slot
    elif extracted.get("is_time_ambiguous"):
        visit.status = VisitStatus.RESCHEDULE_REQUIRED.value
        human_review = True
        decision = "clarify_time_slot"
        reason = "Preferred time is unclear; automatic booking blocked pending human clarification."

    # 7. Confirmed or explicit reschedule with clear slot
    elif call_status in {"confirmed", "reschedule_requested", "in_conversation"}:
        target_slot = state.get("preferred_time_slot") or visit.time_slot
        target_date = visit.scheduled_date or (date.today() + timedelta(days=1))

        # Check if visit already has an active assignment in the same slot
        existing_active = (
            await session.execute(
                select(ScheduleAssignment).where(
                    ScheduleAssignment.visit_id == visit.id,
                    ScheduleAssignment.status == AssignmentStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()

        if existing_active is not None and existing_active.time_slot == target_slot:
            visit.status = VisitStatus.CONFIRMED.value
            assigned_tech_id = existing_active.technician_id
            decision = "confirmed"
            reason = f"Visit confirmed for {target_slot} with assigned technician #{assigned_tech_id}."
        else:
            if existing_active is not None:
                existing_active.status = AssignmentStatus.REASSIGNED.value
                await session.flush()

            tech = await _find_available_technician(
                session, target_date=target_date, slot=target_slot
            )
            if tech is None:
                visit.status = VisitStatus.ESCALATED.value
                visit.escalation_reason = f"All technicians booked for {target_slot}."
                human_review = True
                decision = "slot_full"
                reason = f"Requested slot {target_slot} is full; escalated for manual allocation."
            else:
                visit.time_slot = target_slot
                visit.status = VisitStatus.CONFIRMED.value
                await assign_visit_to_technician(
                    session,
                    visit_id=visit.id,
                    technician_id=tech.id,
                    assigned_date=target_date,
                    time_slot=TimeSlot(target_slot),
                )
                assigned_tech_id = tech.id
                decision = (
                    "rescheduled" if call_status == "reschedule_requested" else "confirmed"
                )
                reason = f"Assigned technician #{tech.id} for {target_slot}."

    await session.flush()

    log_doc = AgentDecisionLogDoc(
        visit_id=visit.id,
        customer_id=customer.id,
        agent_name="decision_agent",
        decision_type=decision,
        summary=reason,
        rule_triggered=decision,
        metadata={
            "urgency": urgency,
            "human_review_required": human_review,
            "assigned_technician_id": assigned_tech_id,
            "timestamp": datetime.now(UTC).isoformat(),
        },
    )
    await _safe_mongo_insert(
        mongo_db, AGENT_DECISION_LOGS_COLLECTION, log_doc.model_dump()
    )

    return {
        "urgency_level": urgency,
        "decision": decision,
        "decision_reason": reason,
        "assigned_technician_id": assigned_tech_id,
        "human_review_required": human_review,
    }


async def human_review_node(state: ShramiiAgentState) -> dict[str, Any]:
    """Terminal handoff node when human intervention is required."""
    transcript = list(state.get("transcript", []))
    transcript.append(
        {
            "speaker": "human_handoff",
            "text": f"Escalated to human review: {state.get('decision_reason')}",
        }
    )
    return {
        "human_review_required": True,
        "transcript": transcript,
    }
