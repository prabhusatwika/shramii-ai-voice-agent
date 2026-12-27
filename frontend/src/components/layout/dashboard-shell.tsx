"use client";

import React, { createContext, useContext, useState } from "react";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { AppHeader } from "@/components/layout/app-header";
import { AppSidebar } from "@/components/layout/app-sidebar";

interface DashboardSearchContextValue {
  searchQuery: string;
}

const DashboardSearchContext = createContext<DashboardSearchContextValue>({
  searchQuery: "",
});

export function useDashboardSearch() {
  return useContext(DashboardSearchContext);
}

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const [searchQuery, setSearchQuery] = useState("");

  return (
    <DashboardSearchContext.Provider value={{ searchQuery }}>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset className="flex min-h-screen flex-col bg-background">
          <AppHeader
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
          />
          <div className="flex-1 p-4 sm:p-6 lg:p-8">
            <div className="mx-auto w-full max-w-7xl">{children}</div>
          </div>
        </SidebarInset>
      </SidebarProvider>
    </DashboardSearchContext.Provider>
  );
}
