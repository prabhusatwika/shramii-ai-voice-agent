# Shramii Voice AI Agent — System Architecture

## 1. High-Level Component Architecture

- **Frontend (`frontend/`):** Next.js 15 App Router dashboard with a deep-navy sidebar, light-themed operational views (`/`, `/call-simulation`, `/customers`, `/schedule`, `/human-review`), and a typed REST client (`src/lib/api-client.ts`).
- **Backend (`backend/`):** FastAPI async API server orchestrating the LangGraph workflow, Groq LLM structured extraction, local RAG lookup, PostgreSQL transactional scheduling, and MongoDB document logging.
- **PostgreSQL (`shramii`):** Authoritative relational store for customers, technicians, visits, waiting list, call responses, and concurrency-safe schedule assignments.
- **MongoDB (`shramii_logs`):** Document store for multi-turn call transcripts, extracted JSON payloads, and agent decision logs.
- **LangSmith:** Cloud observability for graph execution, node routing, and Groq LLM calls.

## 2. Three-Agent LangGraph Workflow

```mermaid
flowchart TD
    Start(["Customer Interaction: IVR / Text Reply"]) --> Calling["Calling Agent Node"]
    Calling --> RouteCalling{"route_after_calling"}

    RouteCalling -->|"already_opted_out / answered / invalid_key / unanswered"| EndNode(["END"])
    RouteCalling -->|"opt_out_requested"| Decision["Decision Agent Node"]
    RouteCalling -->|"confirmed / cancelled / reschedule_requested / in_conversation"| Detail["Detail Agent Node (Groq Structured Output)"]

    Detail -->|"Price or Policy Inquiry"| RAG["Local RAG Retriever (FAQ & Price List)"]
    RAG --> Detail
    Detail -->|"DetailExtractionResult"| Decision

    Decision -->|"Assign / Cancel / Backfill"| PG[("PostgreSQL: Visits & ScheduleAssignments")]
    Decision -->|"Log Decision"| Mongo[("MongoDB: Transcripts, Details & Logs")]
    Decision --> RouteDecision{"route_after_decision"}

    RouteDecision -->|"human_review_required = false"| EndNode
    RouteDecision -->|"human_review_required = true"| Human["Human Review Node"]
    Human --> EndNode
```

## 3. Agent Responsibilities

| Agent / Node | Primary Role | Persistence |
| :--- | :--- | :--- |
| **Calling Agent** | Checks `opted_out`, parses IVR keys (`1`, `2`, `3`, `7`), handles unanswered calls, mind changes, and opt-outs | PostgreSQL `call_responses`, MongoDB `call_transcripts` |
| **Detail Agent** | Extracts `DetailExtractionResult` (English/Hindi) via `ChatGroq`, queries local RAG without inventing facts | MongoDB `extracted_call_details` |
| **Decision Agent** | Enforces burning-smell urgency, unknown-pricing escalation, ambiguous-time blocking, waiting-list backfill, and slot assignment | PostgreSQL `visits`, `schedule_assignments`, `waiting_list_entries`; MongoDB `agent_decision_logs` |
| **Human Review** | Terminal handoff node surfacing escalated/unclear visits to `/human-review` | Surfaced via `GET /api/v1/human-review` |
