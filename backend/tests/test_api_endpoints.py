"""Tests for FastAPI call simulation, workflow results, and human review endpoints."""

from collections.abc import AsyncGenerator
from datetime import date, timedelta
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import DetailExtractionResult
from app.api.routes.agents import get_optional_llm
from app.db.mongodb import close_mongo_client
from app.db.postgres import close_postgres_engine, get_db_session, get_postgres_engine
from app.main import app
from app.models.entities import Customer, Technician, Visit
from app.models.enums import TimeSlot, VisitStatus


class _FakeStructuredRunnable:
    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    async def ainvoke(self, _messages: Any) -> DetailExtractionResult:
        return self._result


class _FakeLLM:
    def __init__(self, result: DetailExtractionResult) -> None:
        self._result = result

    def with_structured_output(self, _schema: type[BaseModel]) -> _FakeStructuredRunnable:
        return _FakeStructuredRunnable(self._result)


@pytest_asyncio.fixture
async def isolated_session() -> AsyncGenerator[AsyncSession, None]:
    engine = get_postgres_engine()
    async with engine.connect() as conn:
        trans = await conn.begin()
        async with AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session
        await trans.rollback()
    await close_mongo_client()
    await close_postgres_engine()


def _override_session(session: AsyncSession) -> Any:
    async def _dep() -> AsyncGenerator[AsyncSession, None]:
        yield session

    return _dep


@pytest_asyncio.fixture
async def api_setup(isolated_session: AsyncSession) -> AsyncGenerator[dict[str, Any], None]:
    tomorrow = date.today() + timedelta(days=1)
    customer = Customer(
        full_name="API Test Customer",
        phone="+91-90000-66001",
        address="10 API Street, Delhi",
        landmark="Near Metro",
        preferred_language="en",
    )
    tech = Technician(
        name="API Test Tech",
        phone="+91-90000-66002",
        specialty="Microwave",
        service_zone="Delhi",
    )
    isolated_session.add_all([customer, tech])
    await isolated_session.flush()

    visit = Visit(
        customer_id=customer.id,
        appliance_type="Microwave Oven",
        issue_description="General issue",
        scheduled_date=tomorrow,
        time_slot=TimeSlot.MORNING.value,
        status=VisitStatus.PENDING.value,
    )
    isolated_session.add(visit)
    await isolated_session.flush()

    yield {"session": isolated_session, "customer": customer, "tech": tech, "visit": visit}
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_simulate_and_keypad_validation(api_setup: dict[str, Any]) -> None:
    session: AsyncSession = api_setup["session"]
    visit: Visit = api_setup["visit"]

    app.dependency_overrides[get_db_session] = _override_session(session)
    app.dependency_overrides[get_optional_llm] = lambda: _FakeLLM(
        DetailExtractionResult(language_detected="en")
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Invalid keypad format -> 422
        bad = await client.post(
            f"/api/v1/calls/{visit.id}/keypad",
            json={"key": "abc"},
        )
        assert bad.status_code == 422

        # Missing visit -> 404
        missing = await client.post(
            "/api/v1/calls/simulate",
            json={"visit_id": 999999, "initial_response": ""},
        )
        assert missing.status_code == 404

        # Press 7 -> invalid_key
        res7 = await client.post(
            f"/api/v1/calls/{visit.id}/keypad",
            json={"key": "7", "call_attempt": 1},
        )
        assert res7.status_code == 200
        assert res7.json()["call_status"] == "invalid_key"


@pytest.mark.asyncio
async def test_reply_503_when_llm_unconfigured(
    api_setup: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session: AsyncSession = api_setup["session"]
    visit: Visit = api_setup["visit"]

    def _raise_unconfigured() -> Any:
        raise RuntimeError("API key not configured")

    monkeypatch.setattr("app.agents.nodes.get_groq_llm", _raise_unconfigured)
    app.dependency_overrides[get_db_session] = _override_session(session)
    app.dependency_overrides[get_optional_llm] = lambda: None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/calls/{visit.id}/reply",
            json={"message": "Microwave is not heating", "call_attempt": 1},
        )
        assert resp.status_code == 503
        assert "GROQ" not in resp.json()["detail"]


@pytest.mark.asyncio
async def test_escalation_results_and_human_review_resolve(
    api_setup: dict[str, Any],
) -> None:
    session: AsyncSession = api_setup["session"]
    visit: Visit = api_setup["visit"]
    tech: Technician = api_setup["tech"]

    app.dependency_overrides[get_db_session] = _override_session(session)
    app.dependency_overrides[get_optional_llm] = lambda: _FakeLLM(
        DetailExtractionResult(
            appliance_type="Microwave Oven",
            appliance_issue="Burning smell reported",
            burning_smell_detected=True,
            language_detected="en",
        )
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Empty reply rejected -> 422
        empty = await client.post(f"/api/v1/calls/{visit.id}/reply", json={"message": ""})
        assert empty.status_code == 422

        # Urgent escalation via customer reply
        esc = await client.post(
            f"/api/v1/calls/{visit.id}/reply",
            json={"message": "There is a burning smell from the microwave", "call_attempt": 1},
        )
        assert esc.status_code == 200
        esc_data = esc.json()
        assert esc_data["decision"] == "escalate_urgent"
        assert esc_data["human_review_required"] is True

        # Retrieve workflow results
        results = await client.get(f"/api/v1/calls/{visit.id}/results")
        assert results.status_code == 200
        res_data = results.json()
        assert res_data["visit_status"] == "escalated"
        assert res_data["is_urgent"] is True

        # List human review cases
        cases = await client.get("/api/v1/human-review")
        assert cases.status_code == 200
        assert any(c["visit_id"] == visit.id for c in cases.json())

        # Resolve without technician_id -> 422
        bad_resolve = await client.post(
            f"/api/v1/human-review/{visit.id}/resolve",
            json={"resolution": "confirm"},
        )
        assert bad_resolve.status_code == 422

        # Resolve with technician
        resolved = await client.post(
            f"/api/v1/human-review/{visit.id}/resolve",
            json={
                "resolution": "reschedule",
                "technician_id": tech.id,
                "time_slot": "15:00-18:00",
                "notes": "Verified safety with customer",
            },
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "confirmed"
        assert resolved.json()["assigned_technician_id"] == tech.id


@pytest.mark.asyncio
async def test_operations_dashboard_customers_schedule(
    api_setup: dict[str, Any],
) -> None:
    session: AsyncSession = api_setup["session"]
    customer: Customer = api_setup["customer"]

    app.dependency_overrides[get_db_session] = _override_session(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        summary = await client.get("/api/v1/dashboard/summary")
        assert summary.status_code == 200
        assert summary.json()["total_visits"] >= 1

        customers = await client.get("/api/v1/customers")
        assert customers.status_code == 200
        assert any(c["id"] == customer.id for c in customers.json())

        schedule = await client.get("/api/v1/schedule")
        assert schedule.status_code == 200
        assert len(schedule.json()["technicians"]) >= 1
