"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Loader2,
  PhoneCall,
  PhoneOff,
  Send,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { shramiiApi } from "@/lib/api-client";
import type {
  AsyncRequestState,
  CustomerDirectoryItemRead,
  WorkflowExecutionResponse,
} from "@/types/api";

interface VisitOption {
  visitId: number;
  customerId: number;
  customerName: string;
  appliance: string;
  timeSlot: string;
  status: string;
  optedOut: boolean;
  language: string;
}

const SCENARIO_PRESETS = [
  { label: "Invalid Key (7)", type: "keypad" as const, value: "7" },
  { label: "No Answer", type: "simulate" as const, value: "" },
  {
    label: "1 then Not Home",
    type: "reply" as const,
    value: "1, actually sorry I will not be home tomorrow.",
  },
  {
    label: "Unclear Time",
    type: "reply" as const,
    value: "Come sometime after lunch, maybe.",
  },
  {
    label: "Burning Smell",
    type: "reply" as const,
    value: "There is a burning smell coming from my washing machine.",
  },
  {
    label: "Hindi AC Issue",
    type: "reply" as const,
    value: "मेरे AC से पानी टपक रहा है। मेरा घर मंदिर के पास है। मुझे सुबह का समय चाहिए।",
  },
  {
    label: "Unknown Cost (RAG)",
    type: "reply" as const,
    value: "What is the cost of an imported Bosch dishwasher inverter board?",
  },
  {
    label: "Do Not Call",
    type: "reply" as const,
    value: "Do not call me again.",
  },
];

export function CallSimulationView() {
  const [customersState, setCustomersState] = useState<
    AsyncRequestState<CustomerDirectoryItemRead[]>
  >({ status: "loading" });
  const [selectedVisitId, setSelectedVisitId] = useState<number | null>(null);
  const [replyText, setReplyText] = useState("");
  const [attempt, setAttempt] = useState(1);
  const [isCallAnswered, setIsCallAnswered] = useState(false);
  const [simState, setSimState] = useState<
    AsyncRequestState<WorkflowExecutionResponse>
  >({ status: "idle" });
  const activeRequestIdRef = useRef(0);

  const handleSelectVisit = (nextVisitId: number) => {
    activeRequestIdRef.current += 1;
    setSelectedVisitId(nextVisitId);
    setReplyText("");
    setAttempt(1);
    setIsCallAnswered(false);
    setSimState({ status: "idle" });
  };

  const loadCustomers = () => {
    setCustomersState({ status: "loading" });
    shramiiApi
      .listCustomers()
      .then((data) => {
        setCustomersState({ status: "success", data });
        const firstVisit = data.flatMap((c) => c.visits)[0];
        if (firstVisit && selectedVisitId === null) {
          setSelectedVisitId(firstVisit.visit_id);
        }
      })
      .catch((err: unknown) =>
        setCustomersState({
          status: "error",
          error: err instanceof Error ? err.message : "Failed to load visits",
        })
      );
  };

  useEffect(() => {
    loadCustomers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const visitOptions = useMemo<VisitOption[]>(() => {
    if (customersState.status !== "success") return [];
    return customersState.data.flatMap((c) =>
      c.visits.map((v) => ({
        visitId: v.visit_id,
        customerId: c.id,
        customerName: c.full_name,
        appliance: v.appliance_type,
        timeSlot: v.time_slot,
        status: v.status,
        optedOut: c.opted_out,
        language: c.preferred_language,
      }))
    );
  }, [customersState]);

  const activeVisit =
    visitOptions.find((v) => v.visitId === selectedVisitId) ?? visitOptions[0];

  const runSimulation = async (
    mode: "simulate" | "keypad" | "reply",
    value: string
  ) => {
    if (!activeVisit || simState.status === "loading") return;
    const requestId = ++activeRequestIdRef.current;
    const targetVisitId = activeVisit.visitId;
    if (mode === "simulate") {
      setIsCallAnswered(false);
    }
    setSimState({ status: "loading" });
    try {
      let result: WorkflowExecutionResponse;
      if (mode === "simulate") {
        result = await shramiiApi.startCallSimulation({
          visit_id: targetVisitId,
          initial_response: value,
          call_attempt: attempt,
        });
      } else if (mode === "keypad") {
        result = await shramiiApi.submitKeypadInput(targetVisitId, {
          key: value,
          call_attempt: attempt,
        });
      } else {
        result = await shramiiApi.submitCustomerReply(targetVisitId, {
          message: value,
          call_attempt: attempt,
        });
      }
      if (requestId !== activeRequestIdRef.current) {
        return;
      }
      if (mode === "simulate") {
        setIsCallAnswered(result.call_status === "answered");
      } else if (
        result.call_status === "already_opted_out" ||
        result.call_status === "unanswered"
      ) {
        setIsCallAnswered(false);
      }
      setSimState({ status: "success", data: result });
      setAttempt((prev) => prev + 1);
      loadCustomers();
    } catch (err: unknown) {
      if (requestId !== activeRequestIdRef.current) {
        return;
      }
      if (mode === "simulate") {
        setIsCallAnswered(false);
      }
      setSimState({
        status: "error",
        error: err instanceof Error ? err.message : "Simulation request failed",
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Control Panel */}
      <Card className="border-slate-200/80 bg-white shadow-xs">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <PhoneCall className="h-4 w-4 text-blue-600" />
            Interactive Voice &amp; Multi-Agent Simulator
          </CardTitle>
          <CardDescription className="text-xs text-slate-500">
            Select a PostgreSQL visit, trigger IVR keypad presses or free-text replies (English/Hindi), and inspect live LangGraph agent outputs.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {customersState.status === "loading" ? (
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading scheduled visits from PostgreSQL...
            </div>
          ) : customersState.status === "error" ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{customersState.error}</span>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="space-y-1.5 md:col-span-2">
                  <label
                    htmlFor="visit-select"
                    className="text-xs font-semibold uppercase tracking-wider text-slate-500"
                  >
                    Select Customer Visit
                  </label>
                  <select
                    id="visit-select"
                    value={activeVisit?.visitId ?? ""}
                    onChange={(e) => handleSelectVisit(Number(e.target.value))}
                    className="h-10 w-full rounded-md border border-slate-200 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                  >
                    {visitOptions.map((opt) => (
                      <option key={opt.visitId} value={opt.visitId}>
                        #{opt.visitId} — {opt.customerName} ({opt.appliance},{" "}
                        {opt.timeSlot}) [{opt.status}]
                        {opt.optedOut ? " [DO NOT CALL]" : ""}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                  <Button
                    type="button"
                    onClick={() => runSimulation("simulate", "answered")}
                    disabled={!activeVisit || simState.status === "loading"}
                    className="h-10 flex-1 bg-blue-600 text-white hover:bg-blue-700"
                  >
                    {simState.status === "loading" ? (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <PhoneCall className="mr-2 h-4 w-4" />
                    )}
                    Simulate Answered Call
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => runSimulation("simulate", "")}
                    disabled={!activeVisit || simState.status === "loading"}
                    className="h-10 flex-1 border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
                  >
                    <PhoneOff className="mr-2 h-4 w-4" />
                    Simulate Unanswered Call
                  </Button>
                </div>
              </div>

              {/* IVR Keypad Controls — shown ONLY after answered call succeeds */}
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  IVR Keypad Actions
                </p>
                {isCallAnswered ? (
                  <div className="space-y-2 rounded-lg border border-blue-100 bg-blue-50/40 p-3">
                    <p className="text-xs font-medium text-blue-900">
                      Press 1 to confirm, 2 to cancel, or 3 to reschedule.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        disabled={!activeVisit || simState.status === "loading"}
                        onClick={() => runSimulation("keypad", "1")}
                        className="border-emerald-200 bg-emerald-50/70 text-emerald-700 hover:bg-emerald-100"
                      >
                        Press 1 (Confirm)
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={!activeVisit || simState.status === "loading"}
                        onClick={() => runSimulation("keypad", "2")}
                        className="border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                      >
                        Press 2 (Cancel)
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={!activeVisit || simState.status === "loading"}
                        onClick={() => runSimulation("keypad", "3")}
                        className="border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100"
                      >
                        Press 3 (Reschedule)
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={!activeVisit || simState.status === "loading"}
                        onClick={() => runSimulation("keypad", "7")}
                        className="border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"
                      >
                        Press 7 (Invalid Key)
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-xs text-slate-500">
                    Select a customer and simulate an answered call to display the IVR keypad.
                  </div>
                )}
              </div>

              {/* Free-Text Customer Reply */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (replyText.trim()) {
                    void runSimulation("reply", replyText.trim());
                  }
                }}
                className="space-y-2"
              >
                <label
                  htmlFor="customer-reply-input"
                  className="text-xs font-semibold uppercase tracking-wider text-slate-500"
                >
                  Customer Free-Text Reply (English / Hindi)
                </label>
                <div className="flex flex-wrap gap-2">
                  <Input
                    id="customer-reply-input"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    placeholder="e.g., 1 My AC is leaking water, near metro gate, morning slot..."
                    className="h-10 min-w-[240px] flex-1 border-slate-200 bg-white"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!activeVisit || simState.status === "loading"}
                    onClick={() =>
                      setReplyText(
                        "There is a burning smell coming from my washing machine. I think something is wrong inside."
                      )
                    }
                    className="h-10 border-red-200 bg-red-50 px-3 text-red-700 hover:bg-red-100 hover:text-red-800"
                  >
                    <AlertTriangle className="mr-1.5 h-4 w-4 text-red-600" />
                    Demo Urgent
                  </Button>
                  <Button
                    type="submit"
                    disabled={
                      !activeVisit ||
                      !replyText.trim() ||
                      simState.status === "loading"
                    }
                    className="h-10 bg-blue-600 px-4 text-white hover:bg-blue-700"
                  >
                    <Send className="mr-2 h-4 w-4" />
                    Send
                  </Button>
                </div>
              </form>

              {/* Quick Scenario Presets */}
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Assignment Scenario Presets
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {SCENARIO_PRESETS.map((preset) => (
                    <Button
                      key={preset.label}
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!activeVisit || simState.status === "loading"}
                      onClick={() => {
                        if (preset.type === "reply") {
                          setReplyText(preset.value);
                        }
                        void runSimulation(preset.type, preset.value);
                      }}
                      className="h-7 border-slate-200 bg-slate-50/70 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      <Sparkles className="mr-1 h-3 w-3 text-blue-600" />
                      {preset.label}
                    </Button>
                  ))}
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Error State */}
      {simState.status === "error" ? (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <PhoneOff className="h-4 w-4 shrink-0" />
          <span>{simState.error}</span>
        </div>
      ) : null}

      {/* Live Workflow Output */}
      {simState.status === "success" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Calling Agent & Transcript */}
          <Card className="border-slate-200/80 bg-white shadow-xs">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm font-semibold text-slate-900">
                  1. Calling Agent
                </CardTitle>
                <StatusBadge status={simState.data.call_status} />
              </div>
              <CardDescription className="text-xs text-slate-500">
                Attempt #{simState.data.call_attempt} &bull; Visit #
                {simState.data.visit_id}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {simState.data.transcript.map((turn, idx) => (
                <div
                  key={`${turn.speaker}-${idx}`}
                  className="rounded-md border border-slate-200 bg-slate-50/70 p-2.5 text-xs"
                >
                  <p className="font-semibold uppercase tracking-wider text-slate-500">
                    {turn.speaker}
                  </p>
                  <p className="mt-1 text-slate-800">{turn.text}</p>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Detail Agent & RAG */}
          <Card className="border-slate-200/80 bg-white shadow-xs">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Bot className="h-4 w-4 text-blue-600" />
                2. Detail Agent &amp; RAG
              </CardTitle>
              <CardDescription className="text-xs text-slate-500">
                Structured Pydantic extraction (Groq) &amp; FAQ lookup
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-md border border-slate-200 bg-slate-950 p-3 font-mono text-[11px] text-slate-100">
                {JSON.stringify(simState.data.extracted_details, null, 2)}
              </pre>
              {Object.keys(simState.data.rag_context).length > 0 ? (
                <div className="rounded-md border border-blue-200 bg-blue-50/60 p-3 text-xs text-blue-900">
                  <p className="font-semibold">RAG Knowledge Base Result</p>
                  <p className="mt-1">
                    {String(simState.data.rag_context.answer ?? "")}
                  </p>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {/* Decision Agent */}
          <Card className="border-slate-200/80 bg-white shadow-xs">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  3. Decision Agent
                </CardTitle>
                <StatusBadge status={simState.data.urgency_level} />
              </div>
              <CardDescription className="text-xs text-slate-500">
                Final PostgreSQL state &amp; routing outcome
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2">
                <span className="text-slate-500">Decision</span>
                <span className="font-mono font-semibold text-slate-900">
                  {simState.data.decision ?? "none"}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2">
                <span className="text-slate-500">Visit Status</span>
                <StatusBadge status={simState.data.visit_status} />
              </div>
              <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2">
                <span className="text-slate-500">Technician ID</span>
                <span className="font-semibold text-slate-900">
                  {simState.data.assigned_technician_id
                    ? `#${simState.data.assigned_technician_id}`
                    : "Unassigned"}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2">
                <span className="text-slate-500">Human Review</span>
                <Badge
                  variant="outline"
                  className={
                    simState.data.human_review_required
                      ? "border-red-200 bg-red-50 text-red-700"
                      : "border-emerald-200 bg-emerald-50 text-emerald-700"
                  }
                >
                  {simState.data.human_review_required ? "Required" : "Not Needed"}
                </Badge>
              </div>
              {simState.data.decision_reason ? (
                <div className="rounded-md border border-slate-200 bg-white p-3 text-slate-700">
                  <p className="font-semibold text-slate-900">Reason</p>
                  <p className="mt-1">{simState.data.decision_reason}</p>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
