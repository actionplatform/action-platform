"use client";

import { ArrowLeft, Blocks, Bot, Cloud, LayoutDashboard, Menu, NotebookPen, PanelLeftClose, PanelLeftOpen, Rocket, Settings, Target, Workflow, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Logo } from "@/components/logo";
import { Tooltip } from "@/components/ui/tooltip";
import { appPath } from "@/lib/app-routes";
import { RAIL_SHORTCUT, saveRail, typingTarget } from "@/lib/rail";
import type { Grants } from "@/lib/permissions";
import type { Org } from "@/lib/types";
import { cn } from "@/lib/utils";
import { OrgPanel } from "./org-panel";
import { OrgSwitcher } from "./org-switcher";
import { type Destination, type NavCounts, countLabel, countNoun, groupDestinations, pageActive, visibleDestinations } from "./nav";
import { type AppScope, useScope } from "./scope";
import { RailUserMenu, UserMenu } from "./user-menu";

export const appItems: { tab: string; label: string; icon: typeof Rocket }[] = [
  { tab: "", label: "Overview", icon: LayoutDashboard },
  { tab: "releases", label: "Releases", icon: Rocket },
  { tab: "scopes", label: "Scopes", icon: Target },
  { tab: "deployments", label: "Deployments", icon: Cloud },
  { tab: "pipelines", label: "Pipelines", icon: Workflow },
  { tab: "services", label: "Services", icon: Blocks },
  { tab: "sessions", label: "Sessions", icon: Bot },
  { tab: "context", label: "Context", icon: NotebookPen },
  { tab: "settings", label: "Settings", icon: Settings },
];

const link = "mx-3 my-0.5 flex h-10 min-h-10 items-center gap-3 rounded-[7px] border px-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";
const on = "border-border bg-surface-selected text-foreground";
const off = "border-transparent text-secondary hover:bg-surface-hover hover:text-foreground";
const focus = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-foreground";
const slide = "transition-[transform,opacity] duration-200 ease-out motion-reduce:transition-none";

function usePanelView() {
  const [orgsOpen, setOrgsOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);

  useEffect(() => {
    if (wasOpen.current && !orgsOpen) trigger.current?.focus();
    wasOpen.current = orgsOpen;
  }, [orgsOpen]);

  const show = useCallback(() => setOrgsOpen(true), []);
  const hide = useCallback(() => setOrgsOpen(false), []);

  return { orgsOpen, show, hide, trigger };
}

type Props = { versions: ReactNode; user: { name: string; email: string }; org: Org; orgs: Org[]; defaultExpanded?: boolean; counts?: NavCounts; grants?: Partial<Grants> };

export function Sidebar({ versions, user, org, orgs, defaultExpanded = false, counts = {}, grants = {} }: Props) {
  const pathname = usePathname();
  const destinations = visibleDestinations(grants);
  const { scope, navOpen: open, setNavOpen: setOpen } = useScope();
  const [expanded, setExpanded] = useState(defaultExpanded);
  const rail = usePanelView();
  const sheet = usePanelView();
  const isActive = (href: string) => pageActive(pathname, href);
  const current = destinations.find((d) => isActive(d.href));
  const section = !scope && current?.pages ? current : null;
  const panelOpen = !!scope || !!section;
  const panelLabel = scope ? `${scope.appName} pages` : section ? `${section.label} pages` : undefined;

  useEffect(() => {
    setOpen(false);
  }, [pathname, setOpen]);

  const hideSheet = sheet.hide;

  useEffect(() => {
    if (!open) hideSheet();
  }, [open, hideSheet]);

  const toggle = useCallback(() => {
    setExpanded((v) => {
      saveRail(!v);
      return !v;
    });
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== RAIL_SHORTCUT || e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented || typingTarget(e.target)) return;
      toggle();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [toggle]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, setOpen]);

  const drawerMenu = (
    <div className="flex h-full flex-col">
      <div className="flex h-[66px] items-center gap-2.5 border-b border-border px-5">
        <Logo className="size-5" />
        <span className="text-[15px] font-semibold">action-platform</span>
        <button type="button" aria-label="Close navigation" onClick={() => setOpen(false)} className="ml-auto flex size-11 items-center justify-center rounded-md text-secondary hover:bg-surface-hover hover:text-foreground"><X className="size-4" /></button>
      </div>
      <div className="border-b border-border px-3 py-3">
        <OrgSwitcher ref={sheet.trigger} org={org} open={sheet.orgsOpen} onOpen={sheet.show} />
      </div>
      {scope ? (
        <AppNav scope={scope} pathname={pathname} />
      ) : (
        <nav aria-label="Main" className="flex-1 overflow-y-auto py-2">
          {destinations.map((d) => (
            <div key={d.href}>
              <Link href={d.href} aria-current={isActive(d.href) ? "page" : undefined} className={cn(link, isActive(d.href) ? on : off)}>
                <d.icon className="size-[18px]" strokeWidth={1.75} />
                <span className="flex-1 truncate">{d.label}</span>
                <CountPill count={counts[d.href]} noun={countNoun(d)} />
              </Link>
              {isActive(d.href) && d.pages?.map((page) => {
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
        {versions}
      </div>
    </div>
  );

  const drawer = (
    <div className="relative h-full overflow-hidden">
      <div inert={sheet.orgsOpen} className={cn("h-full", slide, sheet.orgsOpen ? "-translate-x-full opacity-0" : "translate-x-0 opacity-100")}>{drawerMenu}</div>
      <div inert={!sheet.orgsOpen} aria-hidden={sheet.orgsOpen ? undefined : true} className={cn("absolute inset-0 bg-sidebar py-2", slide, sheet.orgsOpen ? "translate-x-0 opacity-100" : "pointer-events-none translate-x-full opacity-0")}>
        <OrgPanel org={org} orgs={orgs} open={sheet.orgsOpen} onClose={sheet.hide} onSwitched={() => setOpen(false)} />
      </div>
    </div>
  );

  return (
    <>
      <div className="sticky top-0 hidden h-screen shrink-0 self-start md:flex">
        <div className={cn("relative z-10 border-r border-border bg-sidebar transition-[width] duration-200 ease-out motion-reduce:transition-none", expanded ? "w-[232px]" : "w-[72px]")}>
          <div inert={rail.orgsOpen} className={cn("flex h-full flex-col py-3.5", slide, expanded ? "items-stretch px-3" : "items-center", rail.orgsOpen ? "-translate-x-full opacity-0" : "translate-x-0 opacity-100")}>
            {expanded ? (
              <div className="flex items-center gap-1">
                <Logo className="ml-1.5 size-6 shrink-0" />
                <div className="min-w-0 flex-1">
                  <OrgSwitcher ref={rail.trigger} org={org} open={rail.orgsOpen} onOpen={rail.show} />
                </div>
              </div>
            ) : (
              <>
                <Logo className="size-6" />
                <div className="mt-3.5">
                  <OrgSwitcher ref={rail.trigger} org={org} open={rail.orgsOpen} onOpen={rail.show} compact />
                </div>
              </>
            )}
            <nav aria-label="Main" className={cn("mt-3.5 flex min-h-0 flex-1 flex-col overflow-y-auto py-0.5", expanded ? "gap-3" : "items-center gap-1.5")}>
              {expanded
                ? groupDestinations(destinations).map((g) => (
                    <div key={g.name} role="group" aria-label={g.name} className="flex flex-col gap-0.5">
                      <div className="px-3 pb-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{g.name}</div>
                      {g.items.map((d) => (
                        <RailLink key={d.href} destination={d} active={isActive(d.href)} count={counts[d.href]} expanded />
                      ))}
                    </div>
                  ))
                : destinations.map((d) => (
                    <Tooltip key={d.href} label={d.label}>
                      <RailLink destination={d} active={isActive(d.href)} count={counts[d.href]} />
                    </Tooltip>
                  ))}
            </nav>
            <div className={cn("mt-3.5 flex flex-col gap-1.5", !expanded && "items-center")}>
              <RailToggle expanded={expanded} onToggle={toggle} />
              <RailUserMenu name={user.name} email={user.email} versions={versions} expanded={expanded} />
            </div>
          </div>
          <div className={cn("absolute inset-y-0 left-0 z-10 w-[232px] overflow-hidden", !rail.orgsOpen && "pointer-events-none")}>
            <div inert={!rail.orgsOpen} aria-hidden={rail.orgsOpen ? undefined : true} className={cn("h-full border-r border-border bg-sidebar py-2", slide, rail.orgsOpen ? "translate-x-0 opacity-100" : "translate-x-full opacity-0")}>
              <OrgPanel org={org} orgs={orgs} open={rail.orgsOpen} onClose={rail.hide} />
            </div>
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

function CountPill({ count, noun, compact = false }: { count: number | undefined; noun: string; compact?: boolean }) {
  const text = countLabel(count);
  if (!text) return null;
  return (
    <>
      <span aria-hidden="true" className={cn("inline-flex min-w-5 items-center justify-center rounded-full bg-primary px-1.5 font-mono text-[11px] font-semibold leading-5 text-primary-foreground", compact && "absolute -right-0.5 top-0.5 min-w-4 px-1 text-[10px] leading-4")}>{text}</span>
      {!compact && <span className="sr-only">, {text} {noun}</span>}
    </>
  );
}

function RailLink({ destination, active, count, expanded = false }: { destination: Destination; active: boolean; count?: number; expanded?: boolean }) {
  const { href, label, short, icon: Icon } = destination;

  return (
    <Link
      href={href}
      aria-label={expanded ? undefined : countLabel(count) ? `${label}, ${countLabel(count)} ${countNoun(destination)}` : label}
      aria-current={active ? "page" : undefined}
      className={cn(
        "relative flex shrink-0 items-center justify-center rounded-[10px] transition-colors",
        expanded ? "h-10 flex-row justify-start gap-3 px-3 text-sm" : "h-[52px] w-14 flex-col gap-1.5",
        focus,
        active ? "bg-surface-selected text-foreground" : "text-secondary hover:bg-surface-hover hover:text-foreground",
      )}
    >
      <Icon className={expanded ? "size-[18px] shrink-0" : "size-5"} strokeWidth={1.75} aria-hidden="true" />
      {expanded ? <span className="flex-1 truncate">{label}</span> : <span className="text-[10px] leading-none" aria-hidden="true">{short}</span>}
      <CountPill count={count} noun={countNoun(destination)} compact={!expanded} />
    </Link>
  );
}

function RailToggle({ expanded, onToggle }: { expanded: boolean; onToggle: () => void }) {
  const label = expanded ? "Collapse menu" : "Expand menu";
  const Icon = expanded ? PanelLeftClose : PanelLeftOpen;
  return (
    <Tooltip label={label} shortcut={RAIL_SHORTCUT} className={expanded ? "flex" : undefined}>
      <button
        type="button"
        aria-label={label}
        aria-expanded={expanded}
        aria-keyshortcuts={RAIL_SHORTCUT}
        onClick={onToggle}
        className={cn("flex h-10 items-center rounded-[10px] text-secondary transition-colors hover:bg-surface-hover hover:text-foreground", focus, expanded ? "w-full gap-3 px-3 text-sm" : "w-14 justify-center")}
      >
        <Icon className="size-[18px] shrink-0" strokeWidth={1.75} aria-hidden="true" />
        {expanded && <span className="flex-1 truncate text-left">Collapse</span>}
        {expanded && <kbd className="rounded border border-border px-1 font-mono text-[11px]">{RAIL_SHORTCUT}</kbd>}
      </button>
    </Tooltip>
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
