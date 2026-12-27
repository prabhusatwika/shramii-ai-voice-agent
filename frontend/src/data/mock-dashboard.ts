import type {
  AgentActivityItem,
  DashboardMetrics,
  HumanReviewCase,
  NotificationItem,
  TechnicianSummary,
} from "@/types/dashboard";

/**
 * Clearly labelled mock dataset for Phase 1B UI Foundation.
 * Reflects the project scenario: 10 tomorrow appointments, 3 technicians, 4 waiting list customers.
 * No live backend or database calls are made in this phase.
 */
export const MOCK_DATA_LABEL = "MOCK DATA — Phase 1B Preview (No Live Backend Connected)";

export const MOCK_DASHBOARD_METRICS: DashboardMetrics = {
  totalAppointments: 10,
  confirmedAppointments: 6,
  pendingConfirmations: 2,
  cancelledAppointments: 1,
  waitingListCount: 4,
  urgentEscalations: 1,
};

export const MOCK_AGENT_ACTIVITY: AgentActivityItem[] = [
  {
    id: "ACT-101",
    customerName: "Rohan Mehta",
    appliance: "Split AC (1.5 Ton)",
    agent: "Calling Agent",
    action: "Confirmed 09:00–12:00 slot via IVR key 1",
    language: "English",
    status: "confirmed",
    timestamp: "2 mins ago",
  },
  {
    id: "ACT-102",
    customerName: "Sunita Devi",
    appliance: "Microwave Oven",
    agent: "Decision Agent",
    action: "Escalated: customer reported burning smell",
    language: "Hindi",
    status: "escalated",
    timestamp: "6 mins ago",
  },
  {
    id: "ACT-103",
    customerName: "Anil Verma",
    appliance: "Washing Machine",
    agent: "Detail Agent",
    action: "Extracted drain pump issue & landmark (Near Metro Gate 2)",
    language: "Hinglish",
    status: "confirmed",
    timestamp: "11 mins ago",
  },
  {
    id: "ACT-104",
    customerName: "Priya Nair",
    appliance: "Double-Door Refrigerator",
    agent: "Calling Agent",
    action: "Call unanswered — queued for retry attempt #2",
    language: "English",
    status: "pending",
    timestamp: "18 mins ago",
  },
  {
    id: "ACT-105",
    customerName: "Karan Malhotra",
    appliance: "RO Water Purifier",
    agent: "Decision Agent",
    action: "Slot cancelled by customer; checking 4 waiting list entries",
    language: "English",
    status: "cancelled",
    timestamp: "24 mins ago",
  },
  {
    id: "ACT-106",
    customerName: "Meena Joshi",
    appliance: "Front-Load Washer",
    agent: "Detail Agent",
    action: "Confirmed availability; needs afternoon slot re-verification",
    language: "Hindi",
    status: "pending",
    timestamp: "31 mins ago",
  },
];

export const MOCK_TECHNICIANS: TechnicianSummary[] = [
  {
    id: "TECH-01",
    name: "Rajesh Kumar",
    initials: "RK",
    specialty: "AC & Refrigeration",
    zone: "South & Central",
    assignedCount: 2,
    maxSlots: 3,
    slots: [
      {
        slot: "09:00-12:00",
        customerName: "Rohan Mehta",
        appliance: "Split AC",
        status: "booked",
      },
      {
        slot: "12:00-15:00",
        customerName: "Vikash Gupta",
        appliance: "Refrigerator",
        status: "booked",
      },
      {
        slot: "15:00-18:00",
        customerName: null,
        appliance: null,
        status: "available",
      },
    ],
  },
  {
    id: "TECH-02",
    name: "Amit Sharma",
    initials: "AS",
    specialty: "Washing Machine & RO",
    zone: "East & Noida",
    assignedCount: 3,
    maxSlots: 3,
    slots: [
      {
        slot: "09:00-12:00",
        customerName: "Anil Verma",
        appliance: "Washing Machine",
        status: "booked",
      },
      {
        slot: "12:00-15:00",
        customerName: "Neha Kapoor",
        appliance: "RO Purifier",
        status: "booked",
      },
      {
        slot: "15:00-18:00",
        customerName: "Deepak Yadav",
        appliance: "Washing Machine",
        status: "booked",
      },
    ],
  },
  {
    id: "TECH-03",
    name: "Vikram Patel",
    initials: "VP",
    specialty: "Microwave & Kitchen",
    zone: "West & Gurgaon",
    assignedCount: 1,
    maxSlots: 3,
    slots: [
      {
        slot: "09:00-12:00",
        customerName: null,
        appliance: null,
        status: "available",
      },
      {
        slot: "12:00-15:00",
        customerName: "Pooja Singh",
        appliance: "Chimney",
        status: "booked",
      },
      {
        slot: "15:00-18:00",
        customerName: null,
        appliance: null,
        status: "available",
      },
    ],
  },
];

export const MOCK_HUMAN_REVIEW_CASES: HumanReviewCase[] = [
  {
    id: "ESC-201",
    customerName: "Sunita Devi",
    phone: "+91 98XXX X4210",
    appliance: "Microwave Oven",
    reason: "Burning smell reported during operation",
    triggerRule: "Safety Rule: Burning smell triggers urgent human escalation",
    severity: "urgent",
    transcriptSnippet:
      "\"Microwave chalate hi jalne ki smell aa rahi hai aur halka dhuan dikha.\"",
    createdAt: "6 mins ago",
  },
  {
    id: "ESC-202",
    customerName: "Harish Kulkarni",
    phone: "+91 97XXX X1184",
    appliance: "Built-in Dishwasher",
    reason: "Requested quote for imported control board replacement",
    triggerRule: "RAG Rule: Unknown repair pricing triggers human escalation",
    severity: "medium",
    transcriptSnippet:
      "\"Imported Bosch control board ka exact replacement cost kitna hoga?\"",
    createdAt: "19 mins ago",
  },
  {
    id: "ESC-203",
    customerName: "Farhan Siddiqui",
    phone: "+91 99XXX X8832",
    appliance: "Inverter Split AC",
    reason: "Unclear preferred time slot (\"after lunch or maybe late evening\")",
    triggerRule: "Booking Rule: Unclear preferred time must not be auto-booked",
    severity: "low",
    transcriptSnippet:
      "\"Kal dopahar ke baad kabhi bhi ya shayad shaam ko 7 baje ke baad.\"",
    createdAt: "42 mins ago",
  },
];

export const MOCK_NOTIFICATIONS: NotificationItem[] = [
  {
    id: "NOTIF-1",
    title: "Urgent Escalation: Sunita Devi",
    description: "Burning smell reported on Microwave Oven (ESC-201).",
    severity: "urgent",
    time: "6m ago",
  },
  {
    id: "NOTIF-2",
    title: "Slot Opened: 15:00–18:00",
    description: "Karan Malhotra cancelled; 4 waiting list customers eligible.",
    severity: "medium",
    time: "24m ago",
  },
  {
    id: "NOTIF-3",
    title: "Unclear Time Slot Flagged",
    description: "Farhan Siddiqui requires manual slot confirmation.",
    severity: "low",
    time: "42m ago",
  },
];
