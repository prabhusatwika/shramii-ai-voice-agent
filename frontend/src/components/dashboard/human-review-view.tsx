"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  RefreshCw,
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { shramiiApi } from "@/lib/api-client";
import type {
  AsyncRequestState,
  HumanReviewCaseRead,
  HumanReviewResolveResponse,
  TechnicianScheduleRead,
  TimeSlot,
} from "@/types/api";

const SLOTS: TimeSlot[] = ["09:00-12:00", "12:00-15:00", "15:00-18:00"];

export function HumanReviewView() {
  const [casesState, setCasesState] = useState<
    AsyncRequestState<HumanReviewCaseRead[]>
  >({ status: "loading" });
  const [techs, setTechs] = useState<TechnicianScheduleRead[]>([]);
  const [selected, setSelected] = useState<HumanReviewCaseRead | null>(null);
  const [resolution, setResolution] = useState<
    "confirm" | "reschedule" | "cancel"
  >("reschedule");
  const [techId, setTechId] = useState<number>(1);
  const [slot, setSlot] = useState<TimeSlot>("15:00-18:00");
  const [notes, setNotes] = useState("");
  const [resolveState, setResolveState] = useState<
    AsyncRequestState<HumanReviewResolveResponse>
  >({ status: "idle" });

  const loadData = () => {
    setCasesState({ status: "loading" });
    shramiiApi
      .listHumanReviewCases()
      .then((data) => setCasesState({ status: "success", data }))
      .catch((err: unknown) =>
        setCasesState({
          status: "error",
          error:
            err instanceof Error
              ? err.message
              : "Failed to load human review cases",
        })
      );

    shramiiApi
      .getTechnicianSchedule()
      .then((sched) => {
        setTechs(sched.technicians);
        if (sched.technicians[0]) {
          setTechId(sched.technicians[0].id);
        }
      })
      .catch(() => {
        // Non-fatal if schedule fails while listing cases
      });
  };

  useEffect(() => {
    loadData();
  }, []);

  const selectedTech = techs.find((t) => t.id === techId);
  const isSlotOccupied =
    resolution !== "cancel" &&
    selectedTech?.slots.some(
      (s) => s.slot === slot && s.status === "booked" && s.visit_id !== selected?.visit_id
    );

  const handleResolve = async () => {
    if (!selected) return;
    setResolveState({ status: "loading" });
    try {
      const res = await shramiiApi.resolveHumanReviewCase(selected.visit_id, {
        resolution,
        technician_id: resolution === "cancel" ? undefined : techId,
        time_slot: resolution === "cancel" ? undefined : slot,
        notes: notes.trim() || undefined,
      });
      setResolveState({ status: "success", data: res });
      setSelected(null);
      setNotes("");
      loadData();
    } catch (err: unknown) {
      setResolveState({
        status: "error",
        error:
          err instanceof Error ? err.message : "Failed to resolve review case",
      });
    }
  };

  return (
    <div className="space-y-6">
      {resolveState.status === "success" ? (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{resolveState.data.message}</span>
        </div>
      ) : null}

      <Card className="border-slate-200/80 bg-white shadow-xs">
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <div>
            <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <AlertTriangle className="h-4 w-4 text-red-600" />
              Human Review Escalation Queue
            </CardTitle>
            <CardDescription className="text-xs text-slate-500">
              Live escalated, urgent safety, unknown pricing, and reschedule-required visits from PostgreSQL.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            className="h-8 gap-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          {casesState.status === "loading" ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading human review cases...
            </div>
          ) : casesState.status === "error" ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{casesState.error}</span>
            </div>
          ) : casesState.status !== "success" || casesState.data.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No human review cases currently open.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {casesState.data.map((item) => (
                <div
                  key={item.visit_id}
                  className={
                    item.is_urgent
                      ? "flex flex-col justify-between rounded-lg border border-red-200 bg-red-50/40 p-4"
                      : "flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/40 p-4"
                  }
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-500">
                        Visit #{item.visit_id}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {item.is_urgent ? (
                          <StatusBadge status="urgent" />
                        ) : null}
                        <StatusBadge status={item.status} />
                      </div>
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {item.customer_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {item.appliance_type} &bull; {item.time_slot}
                      </p>
                    </div>
                    <p className="text-xs text-slate-700">
                      {item.escalation_reason || item.issue_description}
                    </p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-slate-200/70 pt-3">
                    <span className="font-mono text-[11px] text-slate-500">
                      {item.phone}
                    </span>
                    <Button
                      size="sm"
                      onClick={() => {
                        setSelected(item);
                        setResolution("reschedule");
                        setSlot(
                          SLOTS.includes(item.time_slot as TimeSlot)
                            ? (item.time_slot as TimeSlot)
                            : "15:00-18:00"
                        );
                        setResolveState({ status: "idle" });
                      }}
                      className="h-7 bg-blue-600 px-3 text-xs text-white hover:bg-blue-700"
                    >
                      Resolve
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Resolution Dialog */}
      <Dialog
        open={Boolean(selected)}
        onOpenChange={(open) => {
          if (!open) setSelected(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          {selected ? (
            <>
              <DialogHeader>
                <DialogTitle className="text-base font-semibold text-slate-900">
                  Resolve Visit #{selected.visit_id} — {selected.customer_name}
                </DialogTitle>
                <DialogDescription className="text-xs text-slate-500">
                  {selected.escalation_reason || selected.issue_description}
                </DialogDescription>
              </DialogHeader>

              <div className="space-y-4 text-xs">
                <div className="space-y-1.5">
                  <label className="font-semibold uppercase tracking-wider text-slate-500">
                    Action
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {(["confirm", "reschedule", "cancel"] as const).map(
                      (act) => (
                        <Button
                          key={act}
                          type="button"
                          variant={resolution === act ? "default" : "outline"}
                          onClick={() => setResolution(act)}
                          className={
                            resolution === act
                              ? "bg-blue-600 text-white hover:bg-blue-700"
                              : "border-slate-200"
                          }
                        >
                          {act.charAt(0).toUpperCase() + act.slice(1)}
                        </Button>
                      )
                    )}
                  </div>
                </div>

                {resolution !== "cancel" ? (
                  <>
                    <div className="space-y-1.5">
                      <label
                        htmlFor="resolve-tech"
                        className="font-semibold uppercase tracking-wider text-slate-500"
                      >
                        Technician
                      </label>
                      <select
                        id="resolve-tech"
                        value={techId}
                        onChange={(e) => setTechId(Number(e.target.value))}
                        className="h-9 w-full rounded-md border border-slate-200 bg-white px-2.5 text-sm text-slate-900"
                      >
                        {techs.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.name} ({t.assigned_count}/{t.max_slots} booked)
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="space-y-1.5">
                      <label className="font-semibold uppercase tracking-wider text-slate-500">
                        Time Slot
                      </label>
                      <div className="grid grid-cols-3 gap-2">
                        {SLOTS.map((s) => {
                          const occupied = selectedTech?.slots.some(
                            (ts) =>
                              ts.slot === s &&
                              ts.status === "booked" &&
                              ts.visit_id !== selected.visit_id
                          );
                          return (
                            <Button
                              key={s}
                              type="button"
                              variant={slot === s ? "default" : "outline"}
                              disabled={occupied}
                              onClick={() => setSlot(s)}
                              className={
                                slot === s
                                  ? "bg-blue-600 font-mono text-[11px] text-white"
                                  : "border-slate-200 font-mono text-[11px]"
                              }
                            >
                              {s}
                            </Button>
                          );
                        })}
                      </div>
                      {isSlotOccupied ? (
                        <Badge
                          variant="outline"
                          className="border-red-200 bg-red-50 text-red-700"
                        >
                          Selected technician is already booked in this slot
                        </Badge>
                      ) : null}
                    </div>
                  </>
                ) : null}

                <div className="space-y-1.5">
                  <label
                    htmlFor="resolve-notes"
                    className="font-semibold uppercase tracking-wider text-slate-500"
                  >
                    Reviewer Notes
                  </label>
                  <Input
                    id="resolve-notes"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Optional audit note..."
                    className="h-9 border-slate-200"
                  />
                </div>

                {resolveState.status === "error" ? (
                  <div className="rounded-md border border-red-200 bg-red-50 p-2.5 text-red-700">
                    {resolveState.error}
                  </div>
                ) : null}

                <Button
                  type="button"
                  onClick={handleResolve}
                  disabled={
                    resolveState.status === "loading" || Boolean(isSlotOccupied)
                  }
                  className="h-9 w-full bg-blue-600 text-white hover:bg-blue-700"
                >
                  {resolveState.status === "loading" ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : null}
                  Submit Resolution
                </Button>
              </div>
            </>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
