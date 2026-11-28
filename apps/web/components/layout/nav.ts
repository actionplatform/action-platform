import { Bell, Cloud, FolderGit2, GitBranch, KeyRound, LayoutDashboard, LayoutTemplate, Plug, Radar, Settings, Shield, ShieldCheck, Users, UsersRound, Workflow } from "lucide-react";

import type { LucideIcon } from "lucide-react";

export type SubPage = { href: string; label: string; icon: LucideIcon; exact?: boolean };

export const CONNECT_PAGES: SubPage[] = [
  { href: "/connect/git", label: "Git", icon: GitBranch },
  { href: "/connect/ci", label: "CI", icon: Workflow },
  { href: "/connect/deploy", label: "Deploy", icon: Cloud },
  { href: "/connect/observability", label: "Observability", icon: Radar },
  { href: "/connect/notifications", label: "Notifications", icon: Bell },
];

export const ORGANIZATION_PAGES: SubPage[] = [
  { href: "/organization/members", label: "Members", icon: Users },
  { href: "/organization/teams", label: "Teams", icon: UsersRound },
  { href: "/organization/access", label: "Access", icon: ShieldCheck },
  { href: "/organization/sessions", label: "Sessions", icon: KeyRound },
];

export type Destination = { href: string; label: string; short: string; icon: LucideIcon; hint?: string; pages?: SubPage[]; admin?: boolean };

export const DESTINATIONS: Destination[] = [
  { href: "/dashboard", label: "Dashboard", short: "Home", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", short: "Projects", icon: FolderGit2 },
  { href: "/templates", label: "Templates", short: "Templates", icon: LayoutTemplate },
  { href: "/connect", label: "Connect", short: "Connect", icon: Plug, hint: "Code hosts, pipelines and destinations", pages: CONNECT_PAGES },
  { href: "/organization", label: "Team", short: "Team", icon: Users, hint: "People and what they can do", pages: ORGANIZATION_PAGES },
  { href: "/settings", label: "Settings", short: "Settings", icon: Settings },
  { href: "/admin", label: "Admin", short: "Admin", icon: Shield, admin: true },
];

export function visibleDestinations(showAdmin: boolean): Destination[] {
  return DESTINATIONS.filter((d) => !d.admin || showAdmin);
}

export function subNavPages(pages: SubPage[]): { href: string; label: string; exact?: boolean }[] {
  return pages.map(({ href, label, exact }) => ({ href, label, exact }));
}

export function pageActive(pathname: string, href: string, exact?: boolean): boolean {
  return exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}
