"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { appBase } from "@/lib/app-routes";
import { cn } from "@/lib/utils";

function insideServices(pathname: string, projectId: string, appId: string): boolean {
  const services = `${appBase(projectId, appId)}/services`;

  return pathname === services || pathname.startsWith(`${services}/`);
}

export function AppHeaderSlot({ projectId, appId, children }: { projectId: string; appId: string; children: ReactNode }) {
  return insideServices(usePathname(), projectId, appId) ? null : <>{children}</>;
}

export function AppContent({ projectId, appId, children }: { projectId: string; appId: string; children: ReactNode }) {
  const own = insideServices(usePathname(), projectId, appId);

  return <div className={cn(!own && "mt-6")}>{children}</div>;
}
