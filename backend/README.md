# Shramii Voice AI Agent — Backend (Phase 3B)

FastAPI backend with PostgreSQL (SQLAlchemy 2.x + `asyncpg`), MongoDB (`pymongo.AsyncMongoClient`), LangGraph multi-agent workflow, hosted Groq LLM inference, local RAG, and LangSmith tracing support.

## Prerequisites

- Python 3.12+
- Local PostgreSQL 17 service running (database `shramii`)
- Local MongoDB 8.0 service running (`localhost:27017`)

## 1. Setup & Environment

```powershell
cd D:\sharmii-voice-ai-agent\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Required environment variables in `.env`:
- `DATABASE_URL`, `MONGODB_URL`, `MONGODB_DATABASE`
- `GROQ_API_KEY`, `GROQ_MODEL` (default `llama-3.3-70b-versatile`)
- `LANGSMITH_API_KEY`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_PROJECT`

## 2. Database Architecture & Migrations

- **PostgreSQL (`shramii`):** `customers`, `technicians`, `visits`, `waiting_list_entries`, `call_responses`, `schedule_assignments` (protected by partial unique indexes `uq_active_visit_assignment` and `uq_active_technician_slot` + `SELECT ... FOR UPDATE`).
- **MongoDB (`shramii_logs`):** `call_transcripts`, `extracted_call_details`, `agent_decision_logs`.

```powershell
alembic upgrade head
python -m scripts.seed_data
```

## 3. Multi-Agent LangGraph Workflow

- **State (`app/agents/state.py`):** Strongly typed `ShramiiAgentState` (`customer_id`, `visit_id`, `call_status`, `customer_response`, `call_attempt`, `appliance_issue`, `address_landmark`, `preferred_time_slot`, `extracted_details`, `urgency_level`, `rag_context`, `decision`, `decision_reason`, `assigned_technician_id`, `human_review_required`, `errors`, `transcript`).
- **Calling Agent (`calling_agent_node`):** Handles IVR keys `1`/`2`/`3`, invalid keys, unanswered calls, mind changes, `do_not_call` opt-outs, and persists `CallResponse` (PostgreSQL) + `call_transcripts` (MongoDB).
- **Detail Agent (`detail_agent_node`):** Uses hosted Groq (`ChatGroq.with_structured_output(DetailExtractionResult)`) for English/Hindi extraction without inventing missing facts, and queries local RAG (`app/rag/knowledge_base.py`).
- **Decision Agent (`decision_agent_node`):** Enforces safety (`burning_smell` -> urgent escalation), unknown pricing escalation, ambiguous time blocking, waiting-list backfill, and conflict-free technician assignment via `app/services/schedule_service.py`.
- **Conditional Routing (`app/agents/graph.py`):** `calling_agent` -> (`END` | `decision_agent` | `detail_agent`) -> `decision_agent` -> (`human_review` | `END`).

## 4. Run Simulation & API

```powershell
python -m scripts.simulate_workflow
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

## 5. Testing & Verification

```powershell
python -m pytest -q
python -m ruff check .
python -m compileall app
```
