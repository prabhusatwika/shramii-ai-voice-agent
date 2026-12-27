"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CalendarCheck2,
  CalendarDays,
  CalendarX2,
  Clock,
  Eye,
  Info,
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { StatusBadge } from "@/components/ui/status-badge";
import { StatCard } from "@/components/dashboard/stat-card";
import { useDashboardSearch } from "@/components/layout/dashboard-shell";
import {
  MOCK_AGENT_ACTIVITY,
  MOCK_DASHBOARD_METRICS,
  MOCK_DATA_LABEL,
  MOCK_HUMAN_REVIEW_CASES,
  MOCK_TECHNICIANS,
} from "@/data/mock-dashboard";
import type {
  AsyncRequestState,
  DashboardSummaryRead,
  HumanReviewCaseRead,
} from "@/types/api";
import { shramiiApi } from "@/lib/api-client";
import { cn } from "@/lib/utils";

interface DisplayReviewCase {
  id: string;
  customerName: string;
  phone: string;
  appliance: string;
  reason: string;
  severity: "urgent" | "medium" | "low";
  details: string;
  createdAt: string;
}

export function OverviewView() {
  const { searchQuery } = useDashboardSearch();
  const [selectedCase, setSelectedCase] = useState<DisplayReviewCase | null>(
    null
  );
  const [summaryState, setSummaryState] = useState<
    AsyncRequestState<DashboardSummaryRead>
  >({ status: "loading" });
  const [reviewState, setReviewState] = useState<
    AsyncRequestState<HumanReviewCaseRead[]>
  >({ status: "loading" });

  const loadDashboard = () => {
    setSummaryState({ status: "loading" });
    setReviewState({ status: "loading" });

    shramiiApi
      .getDashboardSummary()
      .then((data) => setSummaryState({ status: "success", data }))
      .catch((err: unknown) =>
        setSummaryState({
          status: "error",
          error: err instanceof Error ? err.message : "Backend unavailable",
        })
      );

    shramiiApi
      .listHumanReviewCases()
      .then((data) => setReviewState({ status: "success", data }))
      .catch((err: unknown) =>
        setReviewState({
          status: "error",
          error: err instanceof Error ? err.message : "Backend unavailable",
        })
      );
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const isLive = summaryState.status === "success";
  const query = searchQuery.trim().toLowerCase();

  const metrics = isLive
    ? {
        total: summaryState.data.total_visits,
        confirmed: summaryState.data.confirmed_visits,
        pending: summaryState.data.pending_visits,
        cancelled: summaryState.data.cancelled_visits,
        urgent: summaryState.data.urgent_cases,
        waitingList: summaryState.data.waiting_list_count,
      }
    : {
        total: MOCK_DASHBOARD_METRICS.totalAppointments,
        confirmed: MOCK_DASHBOARD_METRICS.confirmedAppointments,
        pending: MOCK_DASHBOARD_METRICS.pendingConfirmations,
        cancelled: MOCK_DASHBOARD_METRICS.cancelledAppointments,
        urgent: MOCK_DASHBOARD_METRICS.urgentEscalations,
        waitingList: MOCK_DASHBOARD_METRICS.waitingListCount,
      };

  const activityRows = useMemo(() => {
    const source = isLive
      ? summaryState.data.recent_activity.map((a) => ({
          id: a.id,
          customerName: a.customer_name,
          appliance: a.appliance,
          agent: a.agent,
          action: a.action,
          status: a.status,
          timestamp: a.timestamp
            ? new Date(a.timestamp).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })
            : "—",
        }))
      : MOCK_AGENT_ACTIVITY.map((a) => ({
          id: a.id,
          customerName: a.customerName,
          appliance: `${a.appliance} • ${a.language}`,
          agent: a.agent,
          action: a.action,
          status: a.status,
          timestamp: a.timestamp,
        }));

    if (!query) return source;
    return source.filter(
      (item) =>
        item.customerName.toLowerCase().includes(query) ||
        item.appliance.toLowerCase().includes(query) ||
        item.agent.toLowerCase().includes(query) ||
        item.action.toLowerCase().includes(query)
    );
  }, [isLive, summaryState, query]);

  const technicians = useMemo(() => {
    if (isLive) {
      return summaryState.data.technicians.map((t) => ({
        id: String(t.id),
        name: t.name,
        initials: t.name
          .split(" ")
          .map((n) => n[0])
          .join("")
          .slice(0, 2)
          .toUpperCase(),
        specialty: t.specialty,
        zone: t.service_zone,
        assignedCount: t.assigned_count,
        maxSlots: t.max_slots,
        slots: t.slots.map((s) => ({
          slot: s.slot,
          customerName: s.customer_name,
          appliance: s.appliance_type,
          status: s.status,
        })),
      }));
    }
    return MOCK_TECHNICIANS;
  }, [isLive, summaryState]);

  const reviewCases = useMemo<DisplayReviewCase[]>(() => {
    const source: DisplayReviewCase[] =
      reviewState.status === "success"
        ? reviewState.data.map((c) => ({
            id: `VISIT-${c.visit_id}`,
            customerName: c.customer_name,
            phone: c.phone,
            appliance: c.appliance_type,
            reason: c.escalation_reason || c.issue_description,
            severity: c.is_urgent
              ? "urgent"
              : c.status === "escalated"
                ? "medium"
                : "low",
            details: `${c.issue_description} (${c.scheduled_date} • ${c.time_slot})`,
            createdAt: new Date(c.updated_at).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          }))
        : MOCK_HUMAN_REVIEW_CASES.map((m) => ({
            id: m.id,
            customerName: m.customerName,
            phone: m.phone,
            appliance: m.appliance,
            reason: m.reason,
            severity: m.severity,
            details: m.transcriptSnippet,
            createdAt: m.createdAt,
          }));

    if (!query) return source;
    return source.filter(
      (item) =>
        item.customerName.toLowerCase().includes(query) ||
        item.appliance.toLowerCase().includes(query) ||
        item.reason.toLowerCase().includes(query)
    );
  }, [reviewState, query]);

  return (
    <div className="space-y-6">
      {/* Data Source & Status Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-2.5 shadow-2xs">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <Info className="h-4 w-4 shrink-0 text-blue-600" />
          <span className="font-medium text-slate-800">
            {isLive
              ? "Live Database Data — PostgreSQL & MongoDB Connected"
              : MOCK_DATA_LABEL}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          {summaryState.status === "loading" ? (
            <Badge
              variant="outline"
              className="border-slate-200 bg-slate-50 text-slate-600"
            >
              Loading Live Data...
            </Badge>
          ) : isLive ? (
            <Badge
              variant="outline"
              className="border-emerald-200 bg-emerald-50 text-emerald-700"
            >
              Live API Connected
            </Badge>
          ) : (
            <Badge
              variant="outline"
              className="border-amber-200 bg-amber-50 text-amber-700"
            >
              Mock Fallback (API Offline)
            </Badge>
          )}
          <span>Waiting List:</span>
          <Badge
            variant="outline"
            className="border-blue-200 bg-blue-50 text-blue-700"
          >
            {metrics.waitingList} Customers
          </Badge>
          <span>Urgent:</span>
          <Badge
            variant="outline"
            className="border-red-200 bg-red-50 text-red-700"
          >
            {metrics.urgent} Urgent
          </Badge>
          <Button
            variant="ghost"
            size="sm"
            onClick={loadDashboard}
            className="h-7 gap-1 px-2 text-xs text-slate-600 hover:text-slate-900"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* KPI Metrics Grid */}
      <section aria-label="Appointment summary metrics">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            title="Total Visits"
            value={metrics.total}
            subtitle="Scheduled across 3 technicians"
            icon={CalendarDays}
            tone="blue"
          />
          <StatCard
            title="Confirmed Visits"
            value={metrics.confirmed}
            subtitle="Verified via Calling & Detail agents"
            icon={CalendarCheck2}
            tone="green"
          />
          <StatCard
            title="Pending Visits"
            value={metrics.pending}
            subtitle="Awaiting confirmation or retry"
            icon={Clock}
            tone="amber"
          />
          <StatCard
            title="Cancelled Visits"
            value={metrics.cancelled}
            subtitle={`${metrics.waitingList} waiting list customers available`}
            icon={CalendarX2}
            tone="slate"
          />
        </div>
      </section>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Recent Agent Activity */}
        <Card className="border-slate-200/80 bg-white shadow-xs xl:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between gap-4 pb-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <Bot className="h-4 w-4 text-blue-600" />
                Recent Agent Activity
              </CardTitle>
              <CardDescription className="text-xs text-slate-500">
                {isLive
                  ? "Live MongoDB decision logs and PostgreSQL call responses"
                  : "Simulated agent actions (Mock Fallback)"}
              </CardDescription>
            </div>
            <Badge
              variant="outline"
              className="border-slate-200 bg-slate-50 text-slate-600"
            >
              {activityRows.length} events
            </Badge>
          </CardHeader>
          <CardContent className="px-0 pb-2">
            <Table>
              <TableHeader>
                <TableRow className="border-slate-200 bg-slate-50/70 hover:bg-slate-50/70">
                  <TableHead className="pl-5 text-xs font-semibold text-slate-600">
                    Customer
                  </TableHead>
                  <TableHead className="text-xs font-semibold text-slate-600">
                    Agent
                  </TableHead>
                  <TableHead className="hidden lg:table-cell text-xs font-semibold text-slate-600">
                    Action
                  </TableHead>
                  <TableHead className="text-xs font-semibold text-slate-600">
                    Status
                  </TableHead>
                  <TableHead className="pr-5 text-right text-xs font-semibold text-slate-600">
                    Time
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {activityRows.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="py-8 text-center text-sm text-slate-500"
                    >
                      No agent activity found.
                    </TableCell>
                  </TableRow>
                ) : (
                  activityRows.map((item) => (
                    <TableRow
                      key={item.id}
                      className="border-slate-100 hover:bg-slate-50/60"
                    >
                      <TableCell className="pl-5">
                        <div className="font-medium text-slate-900">
                          {item.customerName}
                        </div>
                        <div className="text-xs text-slate-500">
                          {item.appliance}
                        </div>
                      </TableCell>
                      <TableCell className="whitespace-nowrap">
                        <Badge
                          variant="outline"
                          className="border-blue-200 bg-blue-50/70 text-xs font-medium text-blue-700"
                        >
                          {item.agent}
                        </Badge>
                      </TableCell>
                      <TableCell className="hidden max-w-[13rem] truncate text-xs text-slate-600 lg:table-cell">
                        {item.action}
                      </TableCell>
                      <TableCell className="whitespace-nowrap">
                        <StatusBadge status={item.status} />
                      </TableCell>
                      <TableCell className="whitespace-nowrap pr-5 text-right text-xs text-slate-400">
                        {item.timestamp}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        {/* Technician Availability */}
        <Card className="border-slate-200/80 bg-white shadow-xs">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Wrench className="h-4 w-4 text-blue-600" />
              Technician Availability
            </CardTitle>
            <CardDescription className="text-xs text-slate-500">
              Tomorrow&apos;s 3-slot capacity (no double-booking allowed)
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {technicians.map((tech, index) => (
              <div key={tech.id} className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                      {tech.initials}
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {tech.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {tech.specialty} &bull; {tech.zone}
                      </p>
                    </div>
                  </div>
                  <Badge
                    variant="outline"
                    className={cn(
                      "text-xs",
                      tech.assignedCount >= tech.maxSlots
                        ? "border-amber-200 bg-amber-50 text-amber-700"
                        : "border-emerald-200 bg-emerald-50 text-emerald-700"
                    )}
                  >
                    {tech.assignedCount}/{tech.maxSlots} booked
                  </Badge>
                </div>

                <div className="grid grid-cols-3 gap-1.5">
                  {tech.slots.map((slot) => (
                    <div
                      key={slot.slot}
                      className={cn(
                        "rounded-md border px-2 py-1.5 text-[11px]",
                        slot.status === "booked"
                          ? "border-slate-200 bg-slate-50 text-slate-700"
                          : "border-emerald-200 bg-emerald-50/70 text-emerald-700"
                      )}
                    >
                      <div className="font-mono font-medium">{slot.slot}</div>
                      <div className="truncate text-[10px] opacity-85">
                        {slot.customerName ?? "Open slot"}
                      </div>
                    </div>
                  ))}
                </div>

                {index < technicians.length - 1 ? (
                  <Separator className="bg-slate-100" />
                ) : null}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Human Review Cases */}
      <Card className="border-slate-200/80 bg-white shadow-xs">
        <CardHeader className="flex flex-row items-center justify-between gap-4 pb-3">
          <div>
            <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <AlertTriangle className="h-4 w-4 text-red-600" />
              Human Review Cases
            </CardTitle>
            <CardDescription className="text-xs text-slate-500">
              Escalations triggered by safety, unknown repair pricing, or unclear time rules
            </CardDescription>
          </div>
          <Badge
            variant="outline"
            className="border-red-200 bg-red-50 text-red-700"
          >
            {reviewCases.length} open
          </Badge>
        </CardHeader>
        <CardContent>
          {reviewCases.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">
              No human review cases currently open.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              {reviewCases.map((item) => (
                <div
                  key={item.id}
                  className={cn(
                    "flex flex-col justify-between rounded-lg border p-4 transition-colors",
                    item.severity === "urgent"
                      ? "border-red-200 bg-red-50/40"
                      : "border-slate-200 bg-slate-50/40"
                  )}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-500">
                        {item.id}
                      </span>
                      <StatusBadge status={item.severity} />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {item.customerName}
                      </p>
                      <p className="text-xs text-slate-500">
                        {item.appliance} &bull; {item.createdAt}
                      </p>
                    </div>
                    <p className="text-xs leading-relaxed text-slate-700">
                      {item.reason}
                    </p>
                  </div>

                  <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-200/70 pt-3">
                    <span className="truncate text-[11px] font-medium text-slate-500">
                      {item.phone}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedCase(item)}
                      className="h-7 gap-1.5 border-slate-200 bg-white px-2.5 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Inspect
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Case Inspection Dialog */}
      <Dialog
        open={Boolean(selectedCase)}
        onOpenChange={(open) => {
          if (!open) setSelectedCase(null);
        }}
      >
        <DialogContent className="sm:max-w-lg">
          {selectedCase ? (
            <>
              <DialogHeader>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-slate-500">
                    {selectedCase.id}
                  </span>
                  <StatusBadge status={selectedCase.severity} />
                </div>
                <DialogTitle className="text-lg font-semibold text-slate-900">
                  {selectedCase.customerName} — {selectedCase.appliance}
                </DialogTitle>
                <DialogDescription className="text-xs text-slate-500">
                  {selectedCase.reason}
                </DialogDescription>
              </DialogHeader>
              <div className="space-y-3 text-sm">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Case Details
                  </p>
                  <p className="text-slate-800">{selectedCase.details}</p>
                </div>
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Contact: {selectedCase.phone}</span>
                  <span>Updated {selectedCase.createdAt}</span>
                </div>
              </div>
            </>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
