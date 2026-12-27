import type {
  CallSimulationStartRequest,
  CustomerDirectoryItemRead,
  CustomerReplyRequest,
  DashboardSummaryRead,
  HealthResponse,
  HumanReviewCaseRead,
  HumanReviewResolveRequest,
  HumanReviewResolveResponse,
  KeypadInputRequest,
  ScheduleOverviewRead,
  WorkflowExecutionResponse,
  WorkflowResultRead,
} from "@/types/api";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export function getApiBaseUrl(): string {
  return (
    process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
    DEFAULT_API_BASE_URL
  );
}

export class ApiClientError extends Error {
  readonly statusCode: number;

  constructor(message: string, statusCode: number) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
  }
}

async function requestJson<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiClientError(
      "Unable to reach the backend API. Using mock fallback where available.",
      0
    );
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string" && body.detail.trim()) {
        detail = body.detail;
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new ApiClientError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const shramiiApi = {
  checkHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>("/health");
  },

  startCallSimulation(
    payload: CallSimulationStartRequest
  ): Promise<WorkflowExecutionResponse> {
    return requestJson<WorkflowExecutionResponse>("/api/v1/calls/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  submitKeypadInput(
    visitId: number,
    payload: KeypadInputRequest
  ): Promise<WorkflowExecutionResponse> {
    return requestJson<WorkflowExecutionResponse>(
      `/api/v1/calls/${visitId}/keypad`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  submitCustomerReply(
    visitId: number,
    payload: CustomerReplyRequest
  ): Promise<WorkflowExecutionResponse> {
    return requestJson<WorkflowExecutionResponse>(
      `/api/v1/calls/${visitId}/reply`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  getWorkflowResults(visitId: number): Promise<WorkflowResultRead> {
    return requestJson<WorkflowResultRead>(`/api/v1/calls/${visitId}/results`);
  },

  listHumanReviewCases(): Promise<HumanReviewCaseRead[]> {
    return requestJson<HumanReviewCaseRead[]>("/api/v1/human-review");
  },

  resolveHumanReviewCase(
    visitId: number,
    payload: HumanReviewResolveRequest
  ): Promise<HumanReviewResolveResponse> {
    return requestJson<HumanReviewResolveResponse>(
      `/api/v1/human-review/${visitId}/resolve`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  getDashboardSummary(): Promise<DashboardSummaryRead> {
    return requestJson<DashboardSummaryRead>("/api/v1/dashboard/summary");
  },

  listCustomers(): Promise<CustomerDirectoryItemRead[]> {
    return requestJson<CustomerDirectoryItemRead[]>("/api/v1/customers");
  },

  getTechnicianSchedule(): Promise<ScheduleOverviewRead> {
    return requestJson<ScheduleOverviewRead>("/api/v1/schedule");
  },
};
