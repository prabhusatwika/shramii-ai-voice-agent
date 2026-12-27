# Shramii Voice AI Agent — Integration Design

## 1. Frontend to FastAPI Integration

The Next.js 15 frontend communicates with FastAPI (`NEXT_PUBLIC_API_BASE_URL`, default `http://127.0.0.1:8000`) through a typed client in `frontend/src/lib/api-client.ts` (`shramiiApi` and `ApiClientError`). Every view implements `loading`, `success`, and `error` states (`AsyncRequestState<T>`), with mock data used strictly as a clearly labelled offline fallback on the Overview page.

## 2. Implemented API Endpoints

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health`, `/health/postgres`, `/health/mongodb` | `GET` | Liveness and async database connectivity checks |
| `/api/v1/dashboard/summary` | `GET` | Live KPI counts, 3-technician slot availability, and MongoDB/PG activity |
| `/api/v1/customers` | `GET` | Customer list with visit statuses, language preferences, and `opted_out` flag |
| `/api/v1/schedule` | `GET` | Technician 3-slot matrix and cancelled/rescheduled/escalated visits |
| `/api/v1/calls/simulate` | `POST` | Starts answered (`"answered"`) or unanswered (`""`) call simulation |
| `/api/v1/calls/{visit_id}/keypad` | `POST` | Submits single-digit IVR keypad input (`0-9`) |
| `/api/v1/calls/{visit_id}/reply` | `POST` | Submits English/Hindi free-text reply to the LangGraph workflow |
| `/api/v1/calls/{visit_id}/results` | `GET` | Combines PostgreSQL visit/call state with MongoDB transcripts & logs |
| `/api/v1/human-review` | `GET` | Lists urgent, escalated, and reschedule-required visits |
| `/api/v1/human-review/{visit_id}/resolve` | `POST` | Transactionally confirms, reschedules, or cancels an escalated visit |

## 3. Database Schema & Relationships

### PostgreSQL (`shramii`)
- `customers` (1) → (N) `visits`, (N) `waiting_list_entries`, (N) `call_responses`
- `technicians` (1) → (N) `schedule_assignments`
- `visits` (1) → (N) `call_responses`, (N) `schedule_assignments`

### MongoDB (`shramii_logs`)
- `call_transcripts`: Indexed by `(visit_id, attempt_number)`, `customer_id`, `created_at`
- `extracted_call_details`: Indexed by `visit_id`, `customer_id`, `created_at`
- `agent_decision_logs`: Indexed by `visit_id`, `(agent_name, decision_type)`, `created_at`

## 4. Duplicate Booking Prevention

1. **Database Level:** PostgreSQL partial unique indexes on `schedule_assignments`:
   - `uq_active_visit_assignment` on `(visit_id) WHERE status = 'active'`
   - `uq_active_technician_slot` on `(technician_id, assigned_date, time_slot) WHERE status = 'active'`
2. **Service Level (`app/services/schedule_service.py`):** `assign_visit_to_technician()` acquires `SELECT ... FOR UPDATE` row locks on both `Technician` and `Visit` inside an async transaction.
3. **UI Level (`human-review-view.tsx`):** Occupied slots for the selected technician are disabled in the resolution modal, and `409 Conflict` responses are surfaced cleanly.

## 5. External Integrations (Implemented vs. Proposed)

- **Implemented:**
  - **Groq Cloud API (`langchain-groq`):** Hosted LLM inference (`openai/gpt-oss-20b`) with `max_retries=2, timeout=30.0`.
  - **LangSmith (`langsmith`):** Cloud trace submission to `https://aws.api.smith.langchain.com` (project `shramii-voice-ai-agent`).
- **Proposed (Not Implemented in Current Scope):**
  - **Telephony / Webhook Integration:** In a production telephony deployment (e.g., Twilio / Exotel), inbound voice webhooks (`POST /webhooks/telephony/gather`, `POST /webhooks/telephony/status`) would verify provider signatures, map `CallSid` to `visit_id`, and invoke the same `_execute_workflow_for_visit` service, returning TwiML/IVR prompts instead of JSON. Currently, `/api/v1/calls/simulate`, `/keypad`, and `/reply` serve as the simulation substitute.

## 6. Error, Retry & Human Escalation Handling

- **Error Handling:** FastAPI routes catch `IntegrityError` (`409`), `ValueError` (`400`), missing entities (`404`), and unconfigured LLM (`503`) without leaking raw stack traces or credentials. LangGraph node wrappers record errors into `state["errors"]` and route to `human_review`.
- **Retry Handling:** Unanswered calls record `CallOutcome.UNANSWERED` with `attempt_number` so subsequent retries increment attempt history without losing prior records.
- **Human Escalation:** Burning smell (`urgency_level="urgent"`), unknown RAG pricing, ambiguous time slots, and full technician slots set `human_review_required=True` and route to `human_review`.
