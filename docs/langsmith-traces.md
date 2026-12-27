# Shramii Voice AI Agent — LangSmith Trace Evidence

All traces below were executed against the AWS US LangSmith endpoint (`https://aws.api.smith.langchain.com`) in project **`shramii-voice-ai-agent`**.

## 1. Successful Confirmation Trace
- **Run Name:** `shramii-aws-live-verify`
- **Trace ID:** `01a2b6f0-87d2-731d-aa73-ae0134c26548`
- **Execution Status:** `success`
- **Outcome:** `confirmed` (`Assigned technician #1 for 09:00-12:00.`)
- **URL:** https://aws.smith.langchain.com/o/27b0a33a-5f31-4571-9dc4-350192510714/projects/p/fea64e92-be04-45e0-8edf-60d7feec057e/r/01a2b6f0-87d2-731d-aa73-ae0134c26548?trace_id=01a2b6f0-87d2-731d-aa73-ae0134c26548&start_time=2026-12-27T09:59:06.449843

## 2. Urgent Human-Escalation Trace
*(Note: This is a successful workflow execution that routes to the `human_review` escalation outcome.)*
- **Run Name:** `shramii-sim-urgent-escalation`
- **Trace ID:** `01a2b6f7-5212-74d8-84e5-e2b289b74811`
- **Execution Status:** `success`
- **Outcome:** `escalate_urgent` (`urgency_level="urgent"`, `human_review_required=True`)
- **Child Runs Observed:** `calling_agent` → `route_after_calling` → `detail_agent` (`ChatGroq`) → `decision_agent` → `route_after_decision` → `human_review`
- **URL:** https://aws.smith.langchain.com/o/27b0a33a-5f31-4571-9dc4-350192510714/projects/p/fea64e92-be04-45e0-8edf-60d7feec057e/r/01a2b6f7-5212-74d8-84e5-e2b289b74811?trace_id=01a2b6f7-5212-74d8-84e5-e2b289b74811&start_time=2026-12-27T10:06:31.442386

## 3. Actual Failed / Error Trace (Controlled Test Failure)
- **Run Name:** `shramii-controlled-failed-trace`
- **Trace ID:** `01a2b7eb-f1d6-701b-aa9d-516029ece287`
- **Execution Status:** `error`
- **Error Recorded:** `RuntimeError('Controlled test-only failure: simulated upstream extraction failure')` inside `controlled_failure_node`
- **URL:** https://aws.smith.langchain.com/o/27b0a33a-5f31-4571-9dc4-350192510714/projects/p/fea64e92-be04-45e0-8edf-60d7feec057e/r/01a2b7eb-f1d6-701b-aa9d-516029ece287?trace_id=01a2b7eb-f1d6-701b-aa9d-516029ece287&start_time=2026-12-27T14:33:43.126299
