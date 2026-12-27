# SHRAMII — Voice AI Agent

AI-powered customer calling, appointment confirmation, rescheduling, and technician dispatch system for a home appliance repair service, built with **Next.js 15**, **FastAPI**, **LangGraph**, **LangChain**, **Groq**, **PostgreSQL 17**, **MongoDB 8.0**, and **LangSmith**.

> **Simulation Notice:** The current implementation uses simulated IVR keypad inputs and text-based customer replies (English & Hindi) via the dashboard and REST APIs. It does **not** place real telephone/PSTN calls, perform live microphone speech recognition (ASR), or run live speech synthesis (TTS).

---

## 1. Problem Statement & Overview

Home appliance repair operations lose technician capacity when customers cancel late, are unavailable during scheduled windows, or provide ambiguous timing or safety-critical symptoms over the phone. **Shramii** automates tomorrow's appointment confirmation workflow for **10 scheduled visits**, **3 technicians**, and **4 waiting-list customers** while enforcing strict scheduling safety rules and routing urgent or unclear cases to a human supervisor.

## 2. Main Features

- **Three-Agent LangGraph Workflow:** Calling Agent, Detail Agent, and Decision Agent orchestrated via `StateGraph` with conditional routing and a Human Review handoff node.
- **Bilingual Extraction (English & Hindi):** Structured Pydantic v2 extraction (`DetailExtractionResult`) powered by hosted Groq (`openai/gpt-oss-20b`) without inventing missing customer details.
- **Local RAG Knowledge Base:** Grounded FAQ, policy, and sample repair price-list retrieval (`app/rag/knowledge_base.py`) that escalates unknown pricing instead of fabricating quotes.
- **Concurrency-Safe Scheduling:** PostgreSQL partial unique indexes (`uq_active_visit_assignment`, `uq_active_technician_slot`) paired with `SELECT ... FOR UPDATE` transactions prevent technician double-booking.
- **Human-in-the-Loop Queue:** Dedicated Human Review dashboard (`GET /api/v1/human-review`, `POST /api/v1/human-review/{visit_id}/resolve`) for urgent safety hazards, unknown pricing, and ambiguous slots.
- **Observability:** End-to-end LangSmith cloud tracing (`shramii-voice-ai-agent`) across LangGraph nodes and Groq LLM calls.

## 3. Three-Agent Architecture & LangGraph Routing

1. **Calling Agent (`calling_agent_node`):**
   - Checks `customer.opted_out` (`do_not_call`); skips outbound calls if opted out.
   - Handles IVR keys `1` (confirm), `2` (cancel), `3` (reschedule), invalid keys (e.g. `7`), unanswered calls, mind changes (e.g. pressing `1` then saying they will not be home), and `"Do not call me again"` opt-outs.
   - Persists every attempt in PostgreSQL `call_responses` and transcripts in MongoDB `call_transcripts`.
2. **Detail Agent (`detail_agent_node`):**
   - Uses `ChatGroq.with_structured_output(DetailExtractionResult)` to extract appliance type, issue, address landmark, preferred time slot (`09:00-12:00`, `12:00-15:00`, `15:00-18:00`), ambiguity, burning smell, and opt-out intent in English or Hindi.
   - Queries the local RAG retriever when a price or policy question is detected.
   - Persists extracted payloads to MongoDB `extracted_call_details`.
3. **Decision Agent (`decision_agent_node`):**
   - Applies business rules with a one-line `decision_reason`:
     - Opt-out → marks `customer.opted_out = True`, cancels active assignment.
     - Burning smell → `urgency_level = "urgent"`, `visit.status = "escalated"`, `human_review_required = True`.
     - Unknown repair pricing → escalates to human review.
     - Cancelled visit → releases active assignment and offers freed slot to the top waiting-list entry.
     - Customer not home / ambiguous time → blocks auto-booking, routes to human review.
     - Confirmed / clear reschedule → transactionally assigns an available technician via `schedule_service.py` (or escalates `slot_full` if all technicians are booked).
   - Logs every decision to MongoDB `agent_decision_logs`.
4. **Conditional Routing (`app/agents/graph.py`):**
   - `calling_agent` → `END` (`already_opted_out`, `answered`, `invalid_key`, `unanswered`), `decision_agent` (`opt_out_requested`), or `detail_agent` (all other replies).
   - `detail_agent` → `decision_agent`.
   - `decision_agent` → `human_review` (`human_review_required=True`) or `END`.

## 4. Database Responsibilities & Safety

- **PostgreSQL (`shramii`):** Relational system of record (`customers`, `technicians`, `visits`, `waiting_list_entries`, `call_responses`, `schedule_assignments`).
- **MongoDB (`shramii_logs`):** Flexible conversation and audit documents (`call_transcripts`, `extracted_call_details`, `agent_decision_logs`).
- **Duplicate-Slot Prevention:** Partial unique indexes on `schedule_assignments` (`WHERE status = 'active'`) ensure a visit cannot be assigned to two technicians simultaneously and a technician cannot hold two active visits in the same date + slot.

## 5. Technology Stack

- **Frontend:** Next.js 15 (`15.5.31`), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, Lucide icons.
- **Backend:** Python `3.12.3`, FastAPI, LangGraph, LangChain, `langchain-groq`, LangSmith, Pydantic v2, SQLAlchemy 2.x (`asyncpg`), Alembic, PyMongo (`AsyncMongoClient`).
- **Databases:** PostgreSQL 17, MongoDB 8.0.

## 6. Project Folder Structure

```text
shramii-voice-ai-agent/
├── README.md
├── .gitignore
├── data/
│   └── intent_extraction_samples.jsonl   # 10 Hindi & English extraction samples
├── docs/
│   ├── architecture.md                   # System & Mermaid LangGraph flowchart
│   ├── integration-design.md             # APIs, DBs, webhooks, error & retry design
│   ├── test-results.md                   # 8 assignment test cases & observed results
│   └── langsmith-traces.md               # Successful, escalation & failed trace evidence
├── frontend/                             # Next.js 15 dashboard
│   ├── .env.example
│   └── src/
│       ├── app/                          # /, /call-simulation, /customers, /schedule, /human-review
│       ├── components/                   # Dashboard shell, KPI cards, interactive views
│       ├── lib/api-client.ts             # Typed FastAPI client
│       └── types/                        # TypeScript interfaces
└── backend/                              # FastAPI + LangGraph service
    ├── .env.example
    ├── requirements.txt
    ├── alembic/                          # Async PostgreSQL migrations
    ├── scripts/                          # seed_data.py & simulate_workflow.py
    ├── tests/                            # Pytest suite (25 tests)
    └── app/
        ├── agents/                       # State, LLM factory, nodes, StateGraph
        ├── api/routes/                   # Health, Calls, Human Review, Operations
        ├── core/                         # Pydantic Settings configuration
        ├── db/                           # Async PostgreSQL, MongoDB & collections
        ├── models/                       # SQLAlchemy ORM models & enums
        ├── rag/                          # Local FAQ & repair price-list retriever
        ├── schemas/                      # Pydantic v2 request/response schemas
        └── services/                     # Transactional schedule_service.py
```

## 7. Windows Installation & Environment Setup

### Prerequisites
- Node.js `v22.12+` and npm
- Python `3.12+`
- PostgreSQL 17 running on `localhost:5432` (with empty database `shramii` created)
- MongoDB 8.0 running on `localhost:27017`

### Backend Setup
```powershell
cd D:\sharmii-voice-ai-agent\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` with your local credentials (never commit `.env`):
```env
APP_NAME=Shramii Voice AI Agent API
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
CORS_ORIGINS=http://localhost:3000

DATABASE_URL=postgresql+asyncpg://YOUR_PG_USER:YOUR_PG_PASSWORD@localhost:5432/shramii
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=shramii_logs

GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b

LANGSMITH_API_KEY=your_langsmith_api_key_here
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
LANGSMITH_TRACING=true
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=shramii-voice-ai-agent
```

### Frontend Setup
```powershell
cd D:\sharmii-voice-ai-agent\frontend
npm install --no-audit --no-fund --maxsockets=4
Copy-Item .env.example .env.local
```

## 8. Database Migration & Seed Instructions

```powershell
cd D:\sharmii-voice-ai-agent\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m scripts.seed_data
```
`seed_data.py` is idempotent and populates 10 tomorrow visits, 3 technicians, and 4 waiting-list customers using fictional Indian mock data.

## 9. Running the Application

**Backend (FastAPI):**
```powershell
cd D:\sharmii-voice-ai-agent\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Swagger UI: `http://127.0.0.1:8000/docs`

**Frontend (Next.js 15):**
```powershell
cd D:\sharmii-voice-ai-agent\frontend
npm run dev
```
Dashboard: `http://localhost:3000`

## 10. Test Execution

```powershell
# Backend tests, linter, and bytecode check
cd D:\sharmii-voice-ai-agent\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall app

# Frontend production build
cd D:\sharmii-voice-ai-agent\frontend
npm run build
```

## 11. API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health metadata |
| `GET` | `/health/postgres` | Async PostgreSQL `SELECT 1` check |
| `GET` | `/health/mongodb` | Async MongoDB `ping` check |
| `GET` | `/api/v1/dashboard/summary` | Live KPI counts, technician slots, and MongoDB/PG activity |
| `GET` | `/api/v1/customers` | PostgreSQL customer directory, visits, and opt-out status |
| `GET` | `/api/v1/schedule` | Technician 3-slot matrix and cancelled/rescheduled visits |
| `POST` | `/api/v1/calls/simulate` | Start answered or unanswered call simulation |
| `POST` | `/api/v1/calls/{visit_id}/keypad` | Submit IVR keypad press (`0-9`) |
| `POST` | `/api/v1/calls/{visit_id}/reply` | Submit English/Hindi free-text reply |
| `GET` | `/api/v1/calls/{visit_id}/results` | Combined PostgreSQL + MongoDB workflow results |
| `GET` | `/api/v1/human-review` | List urgent, escalated, and reschedule-required visits |
| `POST` | `/api/v1/human-review/{visit_id}/resolve` | Confirm, reschedule, or cancel a human review case |

## 12. Demo Video & LangSmith Traces

- **Demo Video (Google Drive):** https://drive.google.com/file/d/1pjYHFui4xqh-EypeQHNlbF9Hd1ocf6GA/view?usp=sharing
- **LangSmith Traces:** See [docs/langsmith-traces.md](docs/langsmith-traces.md) for verified successful, urgent-escalation, and failed trace IDs and URLs in project `shramii-voice-ai-agent`.
- **Architecture & Test Docs:** [docs/architecture.md](docs/architecture.md), [docs/integration-design.md](docs/integration-design.md), [docs/test-results.md](docs/test-results.md).

## 13. Known Limitations

- **Simulated IVR & Text Input:** Voice/telephony is simulated in the browser and API; no real PSTN carrier, SIP trunk, ASR, or TTS is connected.
- **Keyword-Scored Local RAG:** Uses a lightweight deterministic LangChain `BaseRetriever` over `app/rag/data/knowledge_base.json` instead of vector embeddings.
- **Sample JSONL Dataset:** [data/intent_extraction_samples.jsonl](data/intent_extraction_samples.jsonl) provides 10 reference structured-extraction examples; the hosted Groq model was not fine-tuned on this file.
