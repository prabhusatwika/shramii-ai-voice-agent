import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { AppointmentStatus, EscalationSeverity } from "@/types/dashboard";

type StatusVariant =
  | AppointmentStatus
  | EscalationSeverity
  | "unanswered"
  | "opted_out";

const STATUS_STYLES: Record<
  StatusVariant,
  { label: string; className: string }
> = {
  confirmed: {
    label: "Confirmed",
    className:
      "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-50",
  },
  pending: {
    label: "Pending",
    className:
      "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-50",
  },
  cancelled: {
    label: "Cancelled",
    className:
      "border-slate-200 bg-slate-100 text-slate-600 hover:bg-slate-100",
  },
  reschedule_required: {
    label: "Reschedule",
    className:
      "border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-50",
  },
  escalated: {
    label: "Escalated",
    className:
      "border-red-200 bg-red-50 text-red-700 hover:bg-red-50",
  },
  urgent: {
    label: "Urgent",
    className:
      "border-red-200 bg-red-50 text-red-700 hover:bg-red-50",
  },
  medium: {
    label: "Medium",
    className:
      "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-50",
  },
  low: {
    label: "Low",
    className:
      "border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-50",
  },
  unanswered: {
    label: "Unanswered",
    className:
      "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-50",
  },
  opted_out: {
    label: "Do Not Call",
    className:
      "border-slate-300 bg-slate-100 text-slate-700 hover:bg-slate-100",
  },
};

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const config =
    STATUS_STYLES[status as StatusVariant] ?? {
      label: status.replace(/_/g, " "),
      className: "border-slate-200 bg-slate-50 text-slate-700",
    };

  return (
    <Badge
      variant="outline"
      className={cn("font-medium tracking-tight", config.className, className)}
    >
      {config.label}
    </Badge>
  );
}
