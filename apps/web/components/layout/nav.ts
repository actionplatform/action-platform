import { Bell, CalendarDays, ClipboardCheck, Cloud, FolderGit2, GitBranch, KeyRound, LayoutDashboard, LayoutTemplate, Package, Plug, Radar, Scale, Settings, ShieldCheck, Users, UsersRound, Workflow } from "lucide-react";

import type { LucideIcon } from "lucide-react";
import type { Grants, Permission } from "@/lib/permissions";

export type SubPage = { href: string; label: string; icon: LucideIcon; exact?: boolean };

export const CONNECT_PAGES: SubPage[] = [
  { href: "/connect/git", label: "Git", icon: GitBranch },
  { href: "/connect/ci", label: "CI", icon: Workflow },
  { href: "/connect/cloud", label: "Cloud", icon: Cloud },
  { href: "/connect/observability", label: "Observability", icon: Radar },
  { href: "/connect/notifications", label: "Notifications", icon: Bell },
];

export const ORGANIZATION_PAGES: SubPage[] = [
  { href: "/organization/members", label: "Members", icon: Users },
  { href: "/organization/teams", label: "Teams", icon: UsersRound },
  { href: "/organization/access", label: "Access", icon: ShieldCheck },
  { href: "/organization/sessions", label: "Sessions", icon: KeyRound },
];

export type Destination = { href: string; label: string; short: string; icon: LucideIcon; hint?: string; pages?: SubPage[]; group: string; permission?: Permission };

export const DESTINATIONS: Destination[] = [
  { href: "/dashboard", label: "Dashboard", short: "Home", icon: LayoutDashboard, group: "Workspace" },
  { href: "/projects", label: "Projects", short: "Projects", icon: FolderGit2, group: "Workspace" },
  { href: "/templates", label: "Templates", short: "Templates", icon: LayoutTemplate, group: "Workspace" },
  { href: "/hub", label: "Registry", short: "Registry", icon: Package, group: "Workspace", hint: "Skills, plugins and assets your organization publishes" },
  { href: "/approvals", label: "Approvals", short: "Approvals", icon: ClipboardCheck, group: "Governance", hint: "Requests waiting for a decision" },
  { href: "/policies", label: "Policies", short: "Policies", icon: Scale, group: "Governance", hint: "Who approves each action" },
  { href: "/calendar", label: "Calendar", short: "Calendar", icon: CalendarDays, group: "Governance", hint: "Production deploys and freeze windows" },
  { href: "/organization", label: "Team", short: "Team", icon: Users, group: "Organization", hint: "People and what they can do", pages: ORGANIZATION_PAGES },
  { href: "/connect", label: "Connect", short: "Connect", icon: Plug, group: "Organization", hint: "Code hosts, pipelines and destinations", pages: CONNECT_PAGES, permission: "org.manage" },
  { href: "/settings", label: "Settings", short: "Settings", icon: Settings, group: "Organization" },
];

export function visibleDestinations(grants: Partial<Grants>): Destination[] {
  return DESTINATIONS.filter((d) => !d.permission || grants[d.permission]);
}

export type NavCounts = Partial<Record<string, number>>;

export function countLabel(count: number | undefined): string | null {
  if (!count || count < 1) return null;
  return count > 99 ? "99+" : String(count);
}

export function subNavPages(pages: SubPage[]): { href: string; label: string; exact?: boolean }[] {
  return pages.map(({ href, label, exact }) => ({ href, label, exact }));
}

export function pageActive(pathname: string, href: string, exact?: boolean): boolean {
  return exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}

export function groupDestinations(destinations: Destination[]): { name: string; items: Destination[] }[] {
  const groups: { name: string; items: Destination[] }[] = [];
  for (const d of destinations) {
    const last = groups[groups.length - 1];
    if (last?.name === d.group) last.items.push(d);
    else groups.push({ name: d.group, items: [d] });
  }
  return groups;
}
