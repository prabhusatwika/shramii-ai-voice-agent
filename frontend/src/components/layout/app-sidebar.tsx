"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AudioWaveform } from "lucide-react";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarSeparator,
  useSidebar,
} from "@/components/ui/sidebar";
import { NAV_ITEMS } from "@/components/layout/nav-config";
import { cn } from "@/lib/utils";

export function AppSidebar() {
  const pathname = usePathname();
  const { isMobile, setOpenMobile } = useSidebar();

  const handleNavClick = () => {
    if (isMobile) {
      setOpenMobile(false);
    }
  };

  return (
    <Sidebar collapsible="icon" className="border-r border-sidebar-border">
      <SidebarHeader className="px-3 py-4">
        <Link
          href="/"
          className="flex items-center gap-3 rounded-lg px-1.5 py-1 text-sidebar-foreground transition-colors hover:bg-sidebar-accent"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-600 text-white shadow-xs">
            <AudioWaveform className="h-5 w-5" />
          </div>
          <div className="flex flex-col overflow-hidden group-data-[collapsible=icon]:hidden">
            <span className="truncate text-sm font-semibold tracking-wide text-white">
              SHRAMII
            </span>
            <span className="truncate text-[11px] text-slate-400">
              Voice AI Dispatch
            </span>
          </div>
        </Link>
      </SidebarHeader>

      <SidebarSeparator className="mx-3 w-auto bg-sidebar-border" />

      <SidebarContent className="px-2 py-3">
        <SidebarGroup>
          <SidebarGroupLabel className="px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Operations
          </SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu className="gap-1">
              {NAV_ITEMS.map((item) => {
                const isActive = pathname === item.href;
                const Icon = item.icon;
                return (
                  <SidebarMenuItem key={item.href}>
                    <SidebarMenuButton
                      render={<Link href={item.href} onClick={handleNavClick} />}
                      isActive={isActive}
                      tooltip={item.title}
                      className={cn(
                        "h-10 rounded-lg px-3 text-slate-300 transition-colors hover:bg-sidebar-accent hover:text-white",
                        isActive &&
                          "bg-blue-600 text-white font-medium hover:bg-blue-600 hover:text-white shadow-xs"
                      )}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="flex-1 truncate">{item.title}</span>
                      {item.badgeCount ? (
                        <span
                          className={cn(
                            "ml-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-semibold group-data-[collapsible=icon]:hidden",
                            isActive
                              ? "bg-white/20 text-white"
                              : "bg-red-500/20 text-red-300"
                          )}
                        >
                          {item.badgeCount}
                        </span>
                      ) : null}
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="p-3 group-data-[collapsible=icon]:hidden">
        <div className="rounded-lg border border-slate-700/70 bg-slate-900/60 p-3 text-xs text-slate-300">
          <div className="flex items-center gap-2 font-medium text-white">
            <span className="h-2 w-2 rounded-full bg-emerald-400" />
            <span>AI Dispatch Ready</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            LangGraph + Groq + PostgreSQL + MongoDB
          </p>
        </div>
      </SidebarFooter>
    </Sidebar>
  );
}
