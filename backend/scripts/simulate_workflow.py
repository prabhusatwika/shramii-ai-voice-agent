"""CLI simulation script demonstrating two LangGraph + LangSmith traces."""

import asyncio
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_shramii_graph
from app.agents.llm import build_trace_config, is_groq_configured
from app.agents.state import DetailExtractionResult, ShramiiAgentState
from app.db.mongodb import close_mongo_client, get_mongo_database
from app.db.postgres import close_postgres_engine, get_postgres_engine
from app.models.entities import Customer, Visit


class _OfflineDemoStructuredRunnable:
    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    async def ainvoke(self, _messages: Any) -> DetailExtractionResult:
        return self._result


class _OfflineDemoLLM:
    """Fallback deterministic LLM when GROQ_API_KEY is not configured locally."""

    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    def with_structured_output(self, _schema: type[BaseModel]) -> _OfflineDemoStructuredRunnable:
        return _OfflineDemoStructuredRunnable(self._result)


async def run_simulation() -> None:
    engine = get_postgres_engine()
    mongo_db = get_mongo_database()
    tomorrow = date.today() + timedelta(days=1)

    async with engine.connect() as conn:
        trans = await conn.begin()
        async with AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            visit = (
                await session.execute(
                    select(Visit).where(Visit.scheduled_date == tomorrow).limit(1)
                )
            ).scalar_one_or_none()
            if visit is None:
                print("No seeded visits found. Run `python -m scripts.seed_data` first.")
                await trans.rollback()
                return

            customer = (
                await session.execute(
                    select(Customer).where(Customer.id == visit.customer_id)
                )
            ).scalar_one()

            use_live_groq = is_groq_configured()
            print(f"Live Groq enabled: {use_live_groq}")

            # Trace 1: Successful Confirmation
            llm_confirm = (
                None
                if use_live_groq
                else _OfflineDemoLLM(
                    DetailExtractionResult(
                        appliance_type=visit.appliance_type,
                        appliance_issue="Confirmed cooling check",
                        address_landmark=customer.landmark,
                        preferred_time_slot="09:00-12:00",
                        language_detected="en",
                    )
                )
            )
            graph_confirm = build_shramii_graph(
                session=session, mongo_db=mongo_db, llm=llm_confirm  # type: ignore[arg-type]
            )
            state_confirm: ShramiiAgentState = {
                "customer_id": customer.id,
                "visit_id": visit.id,
                "call_status": "new",
                "customer_response": "1, please come in the morning 9 to 12.",
                "call_attempt": 99,
                "appliance_issue": visit.issue_description,
                "address_landmark": customer.landmark,
                "preferred_time_slot": visit.time_slot,
                "extracted_details": {},
                "urgency_level": "low",
                "rag_context": {},
                "decision": None,
                "decision_reason": None,
                "assigned_technician_id": None,
                "human_review_required": False,
                "errors": [],
                "transcript": [],
            }
            res1 = await graph_confirm.ainvoke(
                state_confirm,
                config=build_trace_config(
                    run_name="shramii-sim-confirm",
                    customer_id=customer.id,
                    visit_id=visit.id,
                    scenario="confirmation",
                ),
            )
            print("Trace 1 (Confirmation):", res1["decision"], "|", res1["decision_reason"])

            # Trace 2: Urgent Burning Smell Escalation
            llm_urgent = (
                None
                if use_live_groq
                else _OfflineDemoLLM(
                    DetailExtractionResult(
                        appliance_type=visit.appliance_type,
                        appliance_issue="Burning smell from unit",
                        burning_smell_detected=True,
                        language_detected="hi",
                    )
                )
            )
            graph_urgent = build_shramii_graph(
                session=session, mongo_db=mongo_db, llm=llm_urgent  # type: ignore[arg-type]
            )
            state_urgent = dict(state_confirm)
            state_urgent["call_attempt"] = 100
            state_urgent["customer_response"] = "Microwave mein jalne ki smell aa rahi hai!"
            res2 = await graph_urgent.ainvoke(
                state_urgent,  # type: ignore[arg-type]
                config=build_trace_config(
                    run_name="shramii-sim-urgent-escalation",
                    customer_id=customer.id,
                    visit_id=visit.id,
                    scenario="urgent_escalation",
                ),
            )
            print("Trace 2 (Escalation):", res2["decision"], "|", res2["decision_reason"])

        await trans.rollback()
    await close_mongo_client()
    await close_postgres_engine()


if __name__ == "__main__":
    asyncio.run(run_simulation())
