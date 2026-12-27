"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertCircle, Loader2, PhoneOff, RefreshCw, Users } from "lucide-react";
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { StatusBadge } from "@/components/ui/status-badge";
import { useDashboardSearch } from "@/components/layout/dashboard-shell";
import { shramiiApi } from "@/lib/api-client";
import type { AsyncRequestState, CustomerDirectoryItemRead } from "@/types/api";

export function CustomersView() {
  const { searchQuery } = useDashboardSearch();
  const [state, setState] = useState<
    AsyncRequestState<CustomerDirectoryItemRead[]>
  >({ status: "loading" });

  const loadCustomers = () => {
    setState({ status: "loading" });
    shramiiApi
      .listCustomers()
      .then((data) => setState({ status: "success", data }))
      .catch((err: unknown) =>
        setState({
          status: "error",
          error:
            err instanceof Error ? err.message : "Failed to load customers",
        })
      );
  };

  useEffect(() => {
    loadCustomers();
  }, []);

  const query = searchQuery.trim().toLowerCase();
  const filtered = useMemo(() => {
    if (state.status !== "success") return [];
    if (!query) return state.data;
    return state.data.filter(
      (c) =>
        c.full_name.toLowerCase().includes(query) ||
        c.phone.toLowerCase().includes(query) ||
        c.address.toLowerCase().includes(query) ||
        c.visits.some((v) => v.appliance_type.toLowerCase().includes(query))
    );
  }, [state, query]);

  return (
    <Card className="border-slate-200/80 bg-white shadow-xs">
      <CardHeader className="flex flex-row items-center justify-between gap-4">
        <div>
          <CardTitle className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Users className="h-4 w-4 text-blue-600" />
            Customer Directory (PostgreSQL)
          </CardTitle>
          <CardDescription className="text-xs text-slate-500">
            Scheduled customers, waiting list entries, language preferences, and Do-Not-Call opt-out status.
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={loadCustomers}
          className="h-8 gap-1.5 text-xs"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </CardHeader>
      <CardContent className="px-0 pb-2">
        {state.status === "loading" ? (
          <div className="flex items-center gap-2 px-6 py-8 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading customers from PostgreSQL...
          </div>
        ) : state.status === "error" ? (
          <div className="mx-6 mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{state.error}</span>
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="border-slate-200 bg-slate-50/70">
                <TableHead className="pl-6 text-xs font-semibold text-slate-600">
                  Customer
                </TableHead>
                <TableHead className="hidden md:table-cell text-xs font-semibold text-slate-600">
                  Address &amp; Landmark
                </TableHead>
                <TableHead className="text-xs font-semibold text-slate-600">
                  Preferences
                </TableHead>
                <TableHead className="text-xs font-semibold text-slate-600">
                  Visit / Queue Status
                </TableHead>
                <TableHead className="pr-6 text-right text-xs font-semibold text-slate-600">
                  Contact Policy
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((customer) => {
                const latestVisit = customer.visits[0];
                return (
                  <TableRow key={customer.id} className="border-slate-100">
                    <TableCell className="pl-6">
                      <div className="font-medium text-slate-900">
                        {customer.full_name}
                      </div>
                      <div className="font-mono text-xs text-slate-500">
                        {customer.phone}
                      </div>
                    </TableCell>
                    <TableCell className="hidden max-w-xs md:table-cell">
                      <div className="truncate text-xs text-slate-700">
                        {customer.address}
                      </div>
                      {customer.landmark ? (
                        <div className="truncate text-[11px] text-slate-400">
                          Landmark: {customer.landmark}
                        </div>
                      ) : null}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant="outline"
                        className="border-blue-200 bg-blue-50 text-xs uppercase text-blue-700"
                      >
                        {customer.preferred_language}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      {latestVisit ? (
                        <div className="space-y-1">
                          <StatusBadge status={latestVisit.status} />
                          <div className="text-xs text-slate-500">
                            {latestVisit.appliance_type} &bull;{" "}
                            {latestVisit.time_slot}
                          </div>
                        </div>
                      ) : customer.waiting_list_status ? (
                        <div className="space-y-1">
                          <Badge
                            variant="outline"
                            className="border-amber-200 bg-amber-50 text-amber-700"
                          >
                            Waiting List ({customer.waiting_list_status})
                          </Badge>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">No visit</span>
                      )}
                    </TableCell>
                    <TableCell className="pr-6 text-right">
                      {customer.opted_out ? (
                        <Badge
                          variant="outline"
                          className="gap-1 border-red-200 bg-red-50 text-red-700"
                        >
                          <PhoneOff className="h-3 w-3" />
                          Do Not Call
                        </Badge>
                      ) : (
                        <Badge
                          variant="outline"
                          className="border-emerald-200 bg-emerald-50 text-emerald-700"
                        >
                          Callable
                        </Badge>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
