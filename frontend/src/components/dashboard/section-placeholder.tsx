import type { LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface SectionPlaceholderProps {
  title: string;
  description: string;
  icon: LucideIcon;
  plannedCapabilities: string[];
}

export function SectionPlaceholder({
  title,
  description,
  icon: Icon,
  plannedCapabilities,
}: SectionPlaceholderProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-200 bg-blue-50/70 px-4 py-3 text-xs text-blue-900">
        <span className="font-medium">
          Phase 1B UI Shell — Navigation &amp; Layout Ready
        </span>
        <Badge variant="outline" className="border-blue-300 bg-white text-blue-700">
          Backend Integration Pending
        </Badge>
      </div>

      <Card className="border-slate-200/80 bg-white shadow-xs">
        <CardHeader className="flex flex-row items-start gap-4 space-y-0">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-blue-100 bg-blue-50 text-blue-600">
            <Icon className="h-5 w-5" />
          </div>
          <div className="space-y-1">
            <CardTitle className="text-lg font-semibold text-slate-900">
              {title}
            </CardTitle>
            <CardDescription className="text-sm text-slate-600">
              {description}
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Planned Capabilities (Next Phase)
            </p>
            <ul className="space-y-2 text-sm text-slate-700">
              {plannedCapabilities.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-600" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
