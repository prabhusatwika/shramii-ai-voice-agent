import type { LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

type AccentTone = "blue" | "green" | "amber" | "slate" | "red";

const TONE_STYLES: Record<AccentTone, { iconBox: string; value: string }> = {
  blue: {
    iconBox: "bg-blue-50 text-blue-600 border-blue-100",
    value: "text-slate-900",
  },
  green: {
    iconBox: "bg-emerald-50 text-emerald-600 border-emerald-100",
    value: "text-emerald-700",
  },
  amber: {
    iconBox: "bg-amber-50 text-amber-600 border-amber-100",
    value: "text-amber-700",
  },
  slate: {
    iconBox: "bg-slate-100 text-slate-600 border-slate-200",
    value: "text-slate-700",
  },
  red: {
    iconBox: "bg-red-50 text-red-600 border-red-100",
    value: "text-red-700",
  },
};

interface StatCardProps {
  title: string;
  value: number | string;
  subtitle: string;
  icon: LucideIcon;
  tone?: AccentTone;
}

export function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  tone = "blue",
}: StatCardProps) {
  const styles = TONE_STYLES[tone];

  return (
    <Card className="border-slate-200/80 bg-white shadow-xs transition-shadow hover:shadow-sm">
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              {title}
            </p>
            <p className={cn("text-3xl font-semibold tracking-tight", styles.value)}>
              {value}
            </p>
          </div>
          <div
            className={cn(
              "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border",
              styles.iconBox
            )}
          >
            <Icon className="h-5 w-5" />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">{subtitle}</p>
      </CardContent>
    </Card>
  );
}
