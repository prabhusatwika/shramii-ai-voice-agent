import {
  AlertTriangle,
  CalendarClock,
  LayoutDashboard,
  PhoneCall,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { NavHref } from "@/types/dashboard";

export interface NavItem {
  title: string;
  subtitle: string;
  href: NavHref;
  icon: LucideIcon;
  badgeCount?: number;
}

export const NAV_ITEMS: NavItem[] = [
  {
    title: "Overview",
    subtitle: "Tomorrow's dispatch & voice AI operations summary",
    href: "/",
    icon: LayoutDashboard,
  },
  {
    title: "Call Simulation",
    subtitle: "Interactive Hindi & English voice agent simulator",
    href: "/call-simulation",
    icon: PhoneCall,
  },
  {
    title: "Customer Details",
    subtitle: "Appointments, waiting list, and extracted call JSON",
    href: "/customers",
    icon: Users,
  },
  {
    title: "Technician Schedule",
    subtitle: "Slot allocation and conflict-free technician routing",
    href: "/schedule",
    icon: CalendarClock,
  },
  {
    title: "Human Review",
    subtitle: "Urgent safety, unknown pricing, and unclear slot escalations",
    href: "/human-review",
    icon: AlertTriangle,
  },
];
