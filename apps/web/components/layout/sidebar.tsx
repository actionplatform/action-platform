"use client";

import { ArrowLeft, Cloud, LayoutDashboard, Menu, Rocket, Settings, Target, Workflow, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/logo";
import { appPath } from "@/lib/app-routes";
import type { Org } from "@/lib/types";
import { cn } from "@/lib/utils";
import { OrgSwitcher } from "./org-switcher";
import { type Destination, pageActive, visibleDestinations } from "./nav";
import { type AppScope, useScope } from "./scope";
import { RailUserMenu, UserMenu } from "./user-menu";

export const appItems: { tab: string; label: string; icon: typeof Rocket }[] = [
  { tab: "", label: "Overview", icon: LayoutDashboard },
  { tab: "releases", label: "Releases", icon: Rocket },
  { tab: "scopes", label: "Scopes", icon: Target },
  { tab: "deployments", label: "Deployments", icon: Cloud },
  { tab: "pipelines", label: "Pipelines", icon: Workflow },
  { tab: "settings", label: "Settings", icon: Settings },
];

const link = "mx-3 my-0.5 flex h-10 min-h-10 items-center gap-3 rounded-[7px] border px-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";
const on = "border-border bg-surface-selected text-foreground";
const off = "border-transparent text-secondary hover:bg-surface-hover hover:text-foreground";
const focus = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-foreground";

type Props = { versions: { web: string; api: string; lib: string }; user: { name: string; email: string }; org: Org; orgs: Org[]; showAdmin?: boolean };

export function Sidebar({ versions, user, org, orgs, showAdmin = false }: Props) {
  const pathname = usePathname();
  const { scope } = useScope();
  const [open, setOpen] = useState(false);
  const destinations = visibleDestinations(showAdmin);
  const isActive = (href: string) => pageActive(pathname, href);
  const current = destinations.find((d) => isActive(d.href));
  const section = !scope && current?.pages ? current : null;
  const panelOpen = !!scope || !!section;
  const panelLabel = scope ? `${scope.appName} pages` : section ? `${section.label} pages` : undefined;

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  const drawer = (
    <div className="flex h-full flex-col">
      <div className="flex h-[66px] items-center gap-2.5 border-b border-border px-5">
        <Logo className="size-5" />
        <span className="text-[15px] font-semibold">action-platform</span>
        <button type="button" aria-label="Close navigation" onClick={() => setOpen(false)} className="ml-auto flex size-11 items-center justify-center rounded-md text-secondary hover:bg-surface-hover hover:text-foreground"><X className="size-4" /></button>
      </div>
      <div className="border-b border-border px-3 py-3">
        <OrgSwitcher org={org} orgs={orgs} />
      </div>
      {scope ? (
        <AppNav scope={scope} pathname={pathname} />
      ) : (
        <nav aria-label="Main" className="flex-1 overflow-y-auto py-2">
          {destinations.map((d) => (
            <div key={d.href}>
              <Link href={d.href} aria-current={isActive(d.href) ? "page" : undefined} className={cn(link, isActive(d.href) ? on : off)}>
                <d.icon className="size-[18px]" strokeWidth={1.75} />
                {d.label}
              </Link>
              {d.pages?.map((page) => {
                const active = pageActive(pathname, page.href, page.exact);
                return (
                  <Link key={page.href} href={page.href} aria-current={active ? "page" : undefined} className={cn("mx-3 flex h-8 items-center rounded-[6px] pl-[49px] pr-3 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", active ? "bg-surface-hover text-foreground" : "text-secondary hover:text-foreground")}>
                    {page.label}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
      )}
      <UserMenu name={user.name} email={user.email} />
      <div className="flex flex-wrap gap-x-3 border-t border-border-subtle px-5 py-2.5 font-mono text-[11px] text-muted-foreground">
        <span>web {versions.web}</span>
        <span>api {versions.api}</span>
        <span>lib {versions.lib}</span>
      </div>
    </div>
  );

  return (
    <>
      <div className="sticky top-0 hidden h-screen shrink-0 self-start md:flex">
        <div className="relative z-10 flex w-[72px] flex-col items-center border-r border-border bg-sidebar py-3.5">
          <Logo className="size-6" />
          <div className="mt-3.5">
            <OrgSwitcher org={org} orgs={orgs} compact />
          </div>
          <nav aria-label="Main" className="mt-3.5 flex min-h-0 flex-1 flex-col items-center gap-1.5 overflow-y-auto py-0.5">
            {destinations.map((d) => (
              <RailLink key={d.href} destination={d} active={isActive(d.href)} />
            ))}
          </nav>
          <div className="mt-3.5">
            <RailUserMenu name={user.name} email={user.email} versions={versions} />
          </div>
        </div>
        <aside
          aria-label={panelLabel}
          aria-hidden={panelOpen ? undefined : true}
          inert={!panelOpen}
          className={cn("overflow-hidden border-border bg-background transition-[width,opacity] duration-200 ease-out motion-reduce:transition-none", panelOpen ? "w-[220px] border-r opacity-100" : "w-0 opacity-0")}
        >
          <div className="w-[220px]">
            {scope ? <AppNav scope={scope} pathname={pathname} panel /> : section ? <SectionPanel destination={section} pathname={pathname} /> : null}
          </div>
        </aside>
      </div>

      <header className="md:hidden sticky top-0 z-30 flex h-14 items-center gap-2.5 border-b border-border bg-sidebar pl-4 pr-1.5">
        <Logo className="size-5" />
        <span className="truncate text-[15px] font-semibold">action-platform</span>
        <button type="button" aria-label="Open navigation" aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen(true)} className="ml-auto flex size-11 items-center justify-center rounded-md text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
          <Menu className="size-5" />
        </button>
      </header>

      {open && (
        <div className="md:hidden fixed inset-0 z-40" onMouseDown={(e) => { if (e.target === e.currentTarget) setOpen(false); }}>
          <div className="absolute inset-0 bg-background/80" />
          <aside id="mobile-nav" role="dialog" aria-modal="true" aria-label="Navigation" className="absolute inset-y-0 right-0 w-[300px] max-w-[88vw] border-l border-border bg-sidebar">{drawer}</aside>
        </div>
      )}
    </>
  );
}

function RailLink({ destination: { href, label, short, icon: Icon }, active }: { destination: Destination; active: boolean }) {
  return (
    <Link
      href={href}
      aria-label={label}
      aria-current={active ? "page" : undefined}
      className={cn("flex h-[52px] w-14 shrink-0 flex-col items-center justify-center gap-1.5 rounded-[10px] transition-colors", focus, active ? "bg-surface-selected text-foreground" : "text-secondary hover:bg-surface-hover hover:text-foreground")}
    >
      <Icon className="size-5" strokeWidth={1.75} aria-hidden="true" />
      <span className="text-[10px] leading-none" aria-hidden="true">{short}</span>
    </Link>
  );
}

function SectionPanel({ destination: { label, hint, pages = [] }, pathname }: { destination: Destination; pathname: string }) {
  return (
    <nav aria-label={label} className="flex flex-col gap-0.5 px-3 py-5">
      <h2 className="px-2.5 pb-1 text-base font-semibold">{label}</h2>
      {hint && <p className="px-2.5 pb-3.5 text-xs text-secondary">{hint}</p>}
      {pages.map((page) => {
        const current = pageActive(pathname, page.href, page.exact);
        return (
          <Link
            key={page.href}
            href={page.href}
            aria-current={current ? "page" : undefined}
            className={cn("flex h-9 items-center justify-between gap-2 rounded-lg px-2.5 text-sm transition-colors", focus, current ? "bg-surface-selected font-medium text-foreground" : "text-secondary hover:bg-surface-hover hover:text-foreground")}
          >
            <span className="truncate">{page.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

function AppNav({ scope, pathname, panel = false }: { scope: AppScope; pathname: string; panel?: boolean }) {
  return (
    <nav aria-label={scope.appName} className={cn("py-2", !panel && "flex-1")}>
      <Link href={`/projects/${scope.projectId}`} className={cn(link, off)}>
        <ArrowLeft className="size-[18px]" strokeWidth={1.75} />
        <span className="truncate">{scope.projectName}</span>
      </Link>
      <div className="mx-5 mb-1 mt-3 truncate font-mono text-xs text-muted-foreground">{scope.appName}</div>
      {appItems.map(({ tab, label, icon: Icon }) => {
        const href = appPath(scope.projectId, scope.appId, tab);
        const active = tab ? pageActive(pathname, href) : pathname === href;
        return (
          <Link key={label} href={href} aria-current={active ? "page" : undefined} className={cn(link, active ? on : off)}>
            <Icon className="size-[18px]" strokeWidth={1.75} />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
