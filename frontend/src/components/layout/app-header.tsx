"use client";

import { usePathname } from "next/navigation";
import { Bell, ChevronDown, Search } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { StatusBadge } from "@/components/ui/status-badge";
import { NAV_ITEMS } from "@/components/layout/nav-config";
import { MOCK_NOTIFICATIONS } from "@/data/mock-dashboard";

interface AppHeaderProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
}

export function AppHeader({ searchQuery, onSearchChange }: AppHeaderProps) {
  const pathname = usePathname();
  const currentNav =
    NAV_ITEMS.find((item) => item.href === pathname) ?? NAV_ITEMS[0];

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <SidebarTrigger className="text-slate-600 hover:bg-slate-100 hover:text-slate-900" />
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold tracking-tight text-slate-900 sm:text-lg">
            {currentNav.title}
          </h1>
          <p className="hidden truncate text-xs text-slate-500 md:block">
            {currentNav.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {/* Search Interface */}
        <div className="relative hidden w-56 sm:block lg:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input
            type="search"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search customer, appliance..."
            aria-label="Search dashboard"
            className="h-9 border-slate-200 bg-slate-50/80 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:bg-white"
          />
        </div>

        {/* Notification Area */}
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                variant="outline"
                size="icon"
                aria-label="Notifications"
                className="relative h-9 w-9 border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              />
            }
          >
            <Bell className="h-4 w-4" />
            <span className="absolute -top-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-red-600 text-[10px] font-semibold text-white">
              {MOCK_NOTIFICATIONS.length}
            </span>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-80">
            <DropdownMenuGroup>
              <DropdownMenuLabel className="flex items-center justify-between text-xs font-semibold text-slate-700">
                <span>Agent Alerts (Mock)</span>
                <span className="text-[11px] font-normal text-slate-500">
                  {MOCK_NOTIFICATIONS.length} active
                </span>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            {MOCK_NOTIFICATIONS.map((notif) => (
              <DropdownMenuItem
                key={notif.id}
                className="flex flex-col items-start gap-1 py-2.5"
              >
                <div className="flex w-full items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">
                    {notif.title}
                  </span>
                  <StatusBadge status={notif.severity} className="text-[10px]" />
                </div>
                <p className="text-xs text-slate-600">{notif.description}</p>
                <span className="text-[11px] text-slate-400">{notif.time}</span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>

        {/* User Profile Section */}
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                variant="ghost"
                className="flex h-9 items-center gap-2 rounded-lg px-2 hover:bg-slate-100"
              />
            }
          >
            <Avatar className="h-7 w-7 border border-slate-200">
              <AvatarFallback className="bg-blue-600 text-xs font-semibold text-white">
                OP
              </AvatarFallback>
            </Avatar>
            <div className="hidden flex-col items-start text-left md:flex">
              <span className="text-xs font-semibold text-slate-900">
                Ops Supervisor
              </span>
              <span className="text-[11px] text-slate-500">
                Dispatch Desk
              </span>
            </div>
            <ChevronDown className="hidden h-3.5 w-3.5 text-slate-400 md:block" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-52">
            <DropdownMenuGroup>
              <DropdownMenuLabel className="text-xs">
                <p className="font-semibold text-slate-900">Ops Supervisor</p>
                <p className="font-normal text-slate-500">
                  ops@shramii.local (Demo)
                </p>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem disabled>Profile Settings (Phase 2)</DropdownMenuItem>
            <DropdownMenuItem disabled>Escalation Rules (Phase 2)</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
