export type TimeSlot = "09:00-12:00" | "12:00-15:00" | "15:00-18:00";

export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
}

export interface CallSimulationStartRequest {
  visit_id: number;
  initial_response?: string;
  call_attempt?: number;
}

export interface KeypadInputRequest {
  key: string;
  follow_up_text?: string;
  call_attempt?: number;
}

export interface CustomerReplyRequest {
  message: string;
  call_attempt?: number;
}

export interface WorkflowExecutionResponse {
  visit_id: number;
  customer_id: number;
  call_attempt: number;
  call_status: string;
  visit_status: string;
  decision: string | null;
  decision_reason: string | null;
  assigned_technician_id: number | null;
  human_review_required: boolean;
  urgency_level: string;
  rag_context: Record<string, unknown>;
  extracted_details: Record<string, unknown>;
  transcript: Array<{ speaker: string; text: string }>;
}

export interface WorkflowResultRead {
  visit_id: number;
  customer_id: number;
  customer_name: string;
  appliance_type: string;
  scheduled_date: string;
  time_slot: string;
  visit_status: string;
  is_urgent: boolean;
  escalation_reason: string | null;
  assigned_technician_id: number | null;
  call_responses: Array<{
    id: number;
    attempt_number: number;
    outcome: string;
    key_pressed: string | null;
    language_detected: string;
    notes: string | null;
    created_at: string;
  }>;
  latest_transcript: Array<Record<string, unknown>>;
  latest_extracted_details: Record<string, unknown> | null;
  decision_logs: Array<Record<string, unknown>>;
}

export interface HumanReviewCaseRead {
  visit_id: number;
  customer_id: number;
  customer_name: string;
  phone: string;
  appliance_type: string;
  issue_description: string;
  scheduled_date: string;
  time_slot: string;
  status: string;
  is_urgent: boolean;
  escalation_reason: string | null;
  updated_at: string;
}

export interface HumanReviewResolveRequest {
  resolution: "confirm" | "reschedule" | "cancel";
  technician_id?: number;
  time_slot?: TimeSlot;
  notes?: string;
}

export interface HumanReviewResolveResponse {
  visit_id: number;
  status: string;
  assigned_technician_id: number | null;
  time_slot: string;
  message: string;
}

export type AsyncRequestState<T> =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "error"; error: string };

export interface TechnicianSlotRead {
  slot: string;
  visit_id: number | null;
  customer_name: string | null;
  appliance_type: string | null;
  status: "booked" | "available";
}

export interface TechnicianScheduleRead {
  id: number;
  name: string;
  phone: string;
  specialty: string;
  service_zone: string;
  is_active: boolean;
  assigned_count: number;
  max_slots: number;
  slots: TechnicianSlotRead[];
}

export interface RecentActivityRead {
  id: string;
  visit_id: number | null;
  customer_name: string;
  appliance: string;
  agent: string;
  action: string;
  status: string;
  timestamp: string;
}

export interface DashboardSummaryRead {
  total_visits: number;
  confirmed_visits: number;
  pending_visits: number;
  cancelled_visits: number;
  reschedule_required_visits: number;
  escalated_visits: number;
  urgent_cases: number;
  waiting_list_count: number;
  technicians: TechnicianScheduleRead[];
  recent_activity: RecentActivityRead[];
}

export interface CustomerVisitSummaryRead {
  visit_id: number;
  appliance_type: string;
  issue_description: string;
  scheduled_date: string;
  time_slot: string;
  status: string;
  is_urgent: boolean;
  escalation_reason: string | null;
}

export interface CustomerDirectoryItemRead {
  id: number;
  full_name: string;
  phone: string;
  address: string;
  landmark: string | null;
  preferred_language: string;
  opted_out: boolean;
  visits: CustomerVisitSummaryRead[];
  waiting_list_status: string | null;
}

export interface UnassignedVisitRead {
  visit_id: number;
  customer_name: string;
  appliance_type: string;
  scheduled_date: string;
  time_slot: string;
  status: string;
  escalation_reason: string | null;
}

export interface ScheduleOverviewRead {
  scheduled_date: string;
  technicians: TechnicianScheduleRead[];
  cancelled_or_rescheduled: UnassignedVisitRead[];
  waiting_list_count: number;
  generated_at: string;
}
