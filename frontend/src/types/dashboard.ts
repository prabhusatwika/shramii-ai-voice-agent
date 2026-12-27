export type NavHref =
  | "/"
  | "/call-simulation"
  | "/customers"
  | "/schedule"
  | "/human-review";

export type AppointmentStatus =
  | "confirmed"
  | "pending"
  | "cancelled"
  | "escalated"
  | "reschedule_required";

export type EscalationSeverity = "urgent" | "medium" | "low";

export type AgentName =
  | "Calling Agent"
  | "Detail Agent"
  | "Decision Agent"
  | "RAG Agent";

export interface DashboardMetrics {
  totalAppointments: number;
  confirmedAppointments: number;
  pendingConfirmations: number;
  cancelledAppointments: number;
  waitingListCount: number;
  urgentEscalations: number;
}

export interface AgentActivityItem {
  id: string;
  customerName: string;
  appliance: string;
  agent: AgentName;
  action: string;
  language: "English" | "Hindi" | "Hinglish";
  status: AppointmentStatus;
  timestamp: string;
}

export interface TechnicianSlot {
  slot: "09:00-12:00" | "12:00-15:00" | "15:00-18:00";
  customerName: string | null;
  appliance: string | null;
  status: "booked" | "available";
}

export interface TechnicianSummary {
  id: string;
  name: string;
  initials: string;
  specialty: string;
  zone: string;
  assignedCount: number;
  maxSlots: number;
  slots: TechnicianSlot[];
}

export interface HumanReviewCase {
  id: string;
  customerName: string;
  phone: string;
  appliance: string;
  reason: string;
  triggerRule: string;
  severity: EscalationSeverity;
  transcriptSnippet: string;
  createdAt: string;
}

export interface NotificationItem {
  id: string;
  title: string;
  description: string;
  severity: EscalationSeverity;
  time: string;
}
