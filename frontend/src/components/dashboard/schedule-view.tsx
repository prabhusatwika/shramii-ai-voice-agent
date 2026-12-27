"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  CalendarClock,
  Loader2,
  RefreshCw,
  Wrench,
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
import { StatusBadge } from "@/components/ui/status-badge";
import { shramiiApi } from "@/lib/api-client";
import { cn } from "@/lib/utils";
import type { AsyncRequestState, ScheduleOverviewRead } from "@/types/api";

export function ScheduleView() {
  const [state, setState] = useState<AsyncRequestState<ScheduleOverviewRead>>({
    status: "loading",
  });

  const loadSchedule = () => {
    setState({ status: "loading" });
    shramiiApi
      .getTechnicianSchedule()
      .then((data) => setState({ status: "success", data }))
      .catch((err: unknown) =>
        setState({
          status: "error",
          error:
            err instanceof Error ? err.message : "Failed to load schedule",
        })
      );
  };

  useEffect(() => {
    loadSchedule();
  }, []);

  return (
    <div className="space-y-6">
      <Card className="border-slate-200/80 bg-white shadow-xs">
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <div>
            <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <CalendarClock className="h-4 w-4 text-blue-600" />
              Technician Slot Matrix (PostgreSQL)
            </CardTitle>
            <CardDescription className="text-xs text-slate-500">
              Conflict-free slot allocations protected by partial unique indexes. Duplicate bookings are blocked at both UI and database levels.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadSchedule}
            className="h-8 gap-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          {state.status === "loading" ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading technician schedule...
            </div>
          ) : state.status === "error" ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{state.error}</span>
            </div>
          ) : state.status === "success" ? (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              {state.data.technicians.map((tech) => (
                <div
                  key={tech.id}
                  className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/50 p-4"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                        <Wrench className="h-3.5 w-3.5 text-blue-600" />
                        {tech.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {tech.specialty} &bull; {tech.service_zone}
                      </p>
                    </div>
                    <Badge
                      variant="outline"
                      className={cn(
                        "text-xs",
                        tech.assigned_count >= tech.max_slots
                          ? "border-amber-200 bg-amber-50 text-amber-700"
                          : "border-emerald-200 bg-emerald-50 text-emerald-700"
                      )}
                    >
                      {tech.assigned_count}/{tech.max_slots} booked
                    </Badge>
                  </div>

                  <div className="space-y-2">
                    {tech.slots.map((slot) => (
                      <div
                        key={slot.slot}
                        className={cn(
                          "rounded-md border p-3 text-xs",
                          slot.status === "booked"
                            ? "border-slate-200 bg-white"
                            : "border-emerald-200 bg-emerald-50/70"
                        )}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-slate-800">
                            {slot.slot}
                          </span>
                          <Badge
                            variant="outline"
                            className={
                              slot.status === "booked"
                                ? "border-blue-200 bg-blue-50 text-blue-700"
                                : "border-emerald-200 bg-white text-emerald-700"
                            }
                          >
                            {slot.status === "booked" ? "Occupied" : "Available"}
                          </Badge>
                        </div>
                        {slot.customer_name ? (
                          <p className="mt-1.5 text-slate-700">
                            Visit #{slot.visit_id}:{" "}
                            <span className="font-medium">
                              {slot.customer_name}
                            </span>{" "}
                            ({slot.appliance_type})
                          </p>
                        ) : (
                          <p className="mt-1.5 text-emerald-700">
                            Ready for assignment or waiting-list backfill
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card>

      {state.status === "success" ? (
        <Card className="border-slate-200/80 bg-white shadow-xs">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle className="text-base font-semibold text-slate-900">
                Cancelled, Rescheduled &amp; Escalated Visits
              </CardTitle>
              <CardDescription className="text-xs text-slate-500">
                Visits without an active technician slot assignment ({state.data.waiting_list_count} waiting-list customers available)
              </CardDescription>
            </div>
            <Badge variant="outline" className="border-slate-200 bg-slate-50">
              {state.data.cancelled_or_rescheduled.length} visits
            </Badge>
          </CardHeader>
          <CardContent>
            {state.data.cancelled_or_rescheduled.length === 0 ? (
              <p className="text-sm text-slate-500">
                No cancelled or reschedule-required visits.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {state.data.cancelled_or_rescheduled.map((v) => (
                  <div
                    key={v.visit_id}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-500">
                        Visit #{v.visit_id}
                      </span>
                      <StatusBadge status={v.status} />
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-slate-900">
                      {v.customer_name}
                    </p>
                    <p className="text-slate-600">
                      {v.appliance_type} &bull; {v.time_slot}
                    </p>
                    {v.escalation_reason ? (
                      <p className="mt-2 text-red-700">{v.escalation_reason}</p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
