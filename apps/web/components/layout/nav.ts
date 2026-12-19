import { Activity, Blocks, Bot, CalendarDays, ClipboardCheck, Cloud, FolderGit2, GitBranch, KeyRound, LayoutDashboard, LayoutTemplate, ListChecks, LockKeyhole, Monitor, Package, Plug, Repeat, Rocket, Scale, Settings, ShieldCheck, Users, UsersRound, Workflow } from "lucide-react";

import type { LucideIcon } from "lucide-react";
import type { Grants, Permission } from "@/lib/permissions";

export type SubPage = { href: string; label: string; icon: LucideIcon; exact?: boolean; permission?: Permission };

export const CONNECT_PAGES: SubPage[] = [
  { href: "/connect/git", label: "Git", icon: GitBranch },
  { href: "/connect/ci", label: "Pipelines", icon: Workflow },
  { href: "/connect/cloud", label: "Cloud", icon: Cloud },
  { href: "/connect/secrets", label: "Secrets", icon: LockKeyhole },
];

export const LIVE_PAGES: SubPage[] = [
  { href: "/live/tasks", label: "Tasks", icon: ListChecks },
  { href: "/live/routines", label: "Routines", icon: Repeat },
  { href: "/live/machines", label: "Machines", icon: Monitor },
];

export const ORGANIZATION_PAGES: SubPage[] = [
  { href: "/organization/members", label: "Members", icon: Users },
  { href: "/organization/teams", label: "Teams", icon: UsersRound },
  { href: "/organization/access", label: "Access", icon: ShieldCheck },
  { href: "/organization/agent-sessions", label: "Agent sessions", icon: Bot },
  { href: "/organization/sessions", label: "Sessions", icon: KeyRound },
];

export type Destination = { href: string; label: string; short: string; icon: LucideIcon; hint?: string; pages?: SubPage[]; group: string; permission?: Permission; countNoun?: string };

export const DESTINATIONS: Destination[] = [
  { href: "/dashboard", label: "Dashboard", short: "Home", icon: LayoutDashboard, group: "Workspace" },
  { href: "/projects", label: "Projects", short: "Projects", icon: FolderGit2, group: "Workspace" },
  { href: "/live", label: "Live", short: "Live", icon: Activity, group: "Workspace", hint: "Tasks and routines running on your team's machines", pages: LIVE_PAGES, countNoun: "running" },
  { href: "/templates", label: "Templates", short: "Templates", icon: LayoutTemplate, group: "Workspace" },
  { href: "/hub", label: "Registry", short: "Registry", icon: Package, group: "Workspace", hint: "Skills, plugins and assets your organization publishes" },
  { href: "/approvals", label: "Approvals", short: "Approvals", icon: ClipboardCheck, group: "Governance", hint: "Requests waiting for a decision" },
  { href: "/policies", label: "Policies", short: "Policies", icon: Scale, group: "Governance", hint: "Who approves each action" },
  { href: "/calendar", label: "Calendar", short: "Calendar", icon: CalendarDays, group: "Governance", hint: "Production deploys and freeze windows" },
  { href: "/organization", label: "Team", short: "Team", icon: Users, group: "Organization", hint: "People and what they can do", pages: ORGANIZATION_PAGES },
  { href: "/connect", label: "Connect", short: "Connect", icon: Plug, group: "Organization", hint: "Code hosts, pipelines and destinations", pages: CONNECT_PAGES, permission: "connect.manage" },
  { href: "/settings", label: "Settings", short: "Settings", icon: Settings, group: "Organization", permission: "settings.manage" },
];

export function visiblePages(pages: SubPage[], grants: Partial<Grants>): SubPage[] {
  return pages.filter((p) => !p.permission || grants[p.permission]);
}

export function visibleDestinations(grants: Partial<Grants>): Destination[] {
  return DESTINATIONS.filter((d) => !d.permission || grants[d.permission]).map((d) => (d.pages ? { ...d, pages: visiblePages(d.pages, grants) } : d));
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

export function countNoun(destination: Destination): string {
  return destination.countNoun ?? "waiting";
}

export type BarItem = { href: string; label: string; icon: LucideIcon; exact?: boolean };

export type BarContext = { scope: { projectId: string; appId: string } | null; project: { projectId: string; teamId: string | null; manage: boolean } | null };

const PROJECT_PATH = /^\/projects\/([^/]+)/;

export function projectIdOf(pathname: string): string | null {
  const id = PROJECT_PATH.exec(pathname)?.[1];

  return id && id !== "new" ? id : null;
}

export function barItems(pathname: string, { scope, project }: BarContext): BarItem[] {
  if (scope) {
    const base = `/projects/${scope.projectId}/apps/${scope.appId}`;

    return [
      { href: base, label: "Overview", icon: LayoutDashboard, exact: true },
      { href: `${base}/releases`, label: "Releases", icon: Rocket },
      { href: `${base}/deployments`, label: "Deployments", icon: Cloud },
      { href: `${base}/pipelines`, label: "Pipelines", icon: Workflow },
    ];
  }

  const projectId = projectIdOf(pathname);

  if (projectId) {
    const base = `/projects/${projectId}`;
    const owned = project?.projectId === projectId ? project : null;
    const items: BarItem[] = [
      { href: `${base}/insights`, label: "Overview", icon: LayoutDashboard },
      { href: base, label: "Apps", icon: Blocks, exact: true },
    ];

    if (owned?.manage) items.push({ href: `${base}/settings`, label: "Settings", icon: Settings });
    items.push({ href: owned?.teamId ? `/organization/teams/${owned.teamId}` : "/organization/teams", label: "Team", icon: UsersRound });

    return items;
  }

  return [
    { href: "/organization", label: "Organization", icon: Users },
    { href: "/projects", label: "Projects", icon: FolderGit2 },
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/live", label: "Live", icon: Activity },
    { href: "/templates", label: "Templates", icon: LayoutTemplate },
    { href: "/hub", label: "Registry", icon: Package },
  ];
}
