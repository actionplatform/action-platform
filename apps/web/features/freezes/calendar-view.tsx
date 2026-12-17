"use client";

import { AlertCircle, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useMemo, useRef, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { PageFooter } from "@/components/ui/data-table";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";
import type { CalendarDay, CalendarMonth, FreezeRow } from "@/lib/v1";
import { loadCalendar, switchFreeze } from "./actions";
import { FreezeForm } from "./freeze-form";
import { ALL_APPS, appColor, appFilter, bandLabel, barWidth, dayDeploys, dayNumber, dayTitle, freezeReach, freezeWhen, heldText, monthLabel, shiftMonth, WEEKDAYS } from "./model";

type Project = { id: string; name: string };

export function CalendarView({ initial, canCreateOrganization, manageableProjects, projects }: { initial: CalendarMonth; canCreateOrganization: boolean; manageableProjects: Project[]; projects: Project[] }) {
  const [data, setData] = useState(initial);
  const [app, setApp] = useState<string | null>(null);
  const [selected, setSelected] = useState(initial.today);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [switching, setSwitching] = useState<string | null>(null);
  const [loading, start] = useTransition();
  const freezes = usePaged(data.freezes, "freezes");
  const newFreeze = useRef<HTMLButtonElement>(null);

  const colors = useMemo(() => Object.fromEntries(data.apps.map((a, i) => [a.id, appColor(i)])), [data.apps]);
  const names = useMemo(() => ({ apps: Object.fromEntries(data.apps.map((a) => [a.id, a.name])), projects: Object.fromEntries(projects.map((p) => [p.id, p.name])) }), [data.apps, projects]);
  const max = Math.max(1, ...data.days.flatMap((d) => d.deploys.map((r) => r.count)));
  const day = data.days.find((d) => d.date === selected) ?? null;
  const canCreate = canCreateOrganization || manageableProjects.length > 0;
  const todayMonth = data.today.slice(0, 7);
  const appOptions = useMemo(() => [
    { value: ALL_APPS, label: "All apps" },
    ...data.apps.map((a) => ({ value: a.id, label: a.name, icon: <span className={cn("size-2 rounded-sm", colors[a.id])} /> })),
  ], [data.apps, colors]);

  const closeForm = () => {
    setCreating(false);
    newFreeze.current?.focus({ preventScroll: true });
  };

  const load = (month: string, nextApp: string | null, pick?: string) => {
    setError(null);
    start(async () => {
      const r = await loadCalendar(month, nextApp);
      if (!r.ok) { setError(r.error); return; }
      setData(r.data);
      setApp(nextApp);
      setSelected(pick ?? (r.data.month === r.data.today.slice(0, 7) ? r.data.today : `${r.data.month}-01`));
    });
  };

  const toggle = (freeze: FreezeRow) => {
    setError(null);
    setSwitching(freeze.id);
    start(async () => {
      const r = await switchFreeze(freeze.id, !freeze.enabled);
      setSwitching(null);
      if (!r.ok) { setError(r.error); return; }
      const fresh = await loadCalendar(data.month, app);
      if (fresh.ok) setData(fresh.data);
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1">
          <Button variant="outline" size="icon" aria-label="Previous month" onClick={() => load(shiftMonth(data.month, -1), app)} disabled={loading}><ChevronLeft className="size-4" /></Button>
          <span className="min-w-[132px] text-center text-sm font-semibold" aria-live="polite">{monthLabel(data.month)}</span>
          <Button variant="outline" size="icon" aria-label="Next month" onClick={() => load(shiftMonth(data.month, 1), app)} disabled={loading}><ChevronRight className="size-4" /></Button>
        </div>
        <Button variant="outline" size="sm" onClick={() => (data.month === todayMonth ? setSelected(data.today) : load(todayMonth, app, data.today))} disabled={loading}>Today</Button>
        <Select aria-label="App" searchable searchLabel="Search apps" size="sm" className="w-48" value={app ?? ALL_APPS} options={appOptions} onChange={(v) => load(data.month, appFilter(v), selected)} />
        {canCreate && (
          <Button ref={newFreeze} size="sm" className="ml-auto" aria-expanded={creating} aria-controls={creating ? "new-freeze-form" : undefined} onClick={() => setCreating(true)}><Plus className="size-4" /> New freeze</Button>
        )}
      </div>

      {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(300px,28%)] xl:items-start">
        <div className="min-w-0 space-y-2">
          <section aria-label={monthLabel(data.month)} aria-busy={loading || undefined} className={cn("overflow-hidden rounded-lg border border-border", loading && "opacity-60")}>
            <div className="overflow-x-auto">
              <div className="min-w-[560px]">
                <div className="grid grid-cols-7 border-b border-border-subtle bg-surface">
                  {WEEKDAYS.map((w) => <div key={w} className="px-2 py-1.5 text-xs text-secondary">{w}</div>)}
                </div>
                <div className="grid grid-cols-7">
                  {data.days.map((d) => (
                    <DayCell key={d.date} day={d} today={d.date === data.today} selected={d.date === selected} colors={colors} max={max} onPick={() => setSelected(d.date)} />
                  ))}
                </div>
              </div>
            </div>
          </section>
          <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-secondary">
            <span className="flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm border border-status-bad/60 bg-status-bad/15" />Freeze</span>
            <span className="text-muted-foreground">Times in {data.timezone}</span>
          </p>
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          {creating ? (
            <FreezeForm
              id="new-freeze-form"
              apps={data.apps}
              projects={manageableProjects}
              organization={canCreateOrganization}
              timezone={data.timezone}
              onCancel={closeForm}
              onCreated={() => { closeForm(); load(data.month, app, selected); }}
            />
          ) : day && (
            <Panel aria-labelledby="calendar-day">
              <PanelHeader title={<span id="calendar-day">{dayTitle(day.date)}</span>} />
              <PanelBody className="space-y-3 text-sm">
                {day.freezes.length > 0 && (
                  <ul className="space-y-1 text-status-bad">
                    {day.freezes.map((b, i) => <li key={`${b.freeze_id}-${i}`}>{b.name} · {bandLabel(b)}</li>)}
                  </ul>
                )}
                {day.held > 0 && (
                  <p className="flex gap-2 rounded-md border border-status-bad/40 bg-status-bad/10 px-3 py-2.5 leading-5">
                    <AlertCircle aria-hidden className="mt-0.5 size-4 shrink-0 text-status-bad" />
                    <span>{heldText(day)}</span>
                  </p>
                )}
                {day.deploys.length === 0 ? (
                  <p className="text-secondary">No production deploy.</p>
                ) : (
                  <ul className="divide-y divide-border-subtle">
                    {day.deploys.map((r) => (
                      <li key={r.app_id} className="flex items-center gap-2.5 py-2.5">
                        <span aria-hidden className={cn("size-2.5 shrink-0 rounded-sm", colors[r.app_id])} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-medium">{r.app}</span>
                          <span className="block text-xs text-secondary">{r.count} deploy{r.count === 1 ? "" : "s"} · last <span className="font-mono">{r.last_version}</span></span>
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
                <p className="text-xs text-muted-foreground">From the deployment records: deploys that shipped to a scope of criticality high or critical.</p>
              </PanelBody>
            </Panel>
          )}

          <Panel aria-labelledby="calendar-freezes">
            <PanelHeader title={<span id="calendar-freezes">Freezes</span>} />
            {data.freezes.length === 0 ? (
              <PanelBody className="text-sm text-secondary">No freeze yet.</PanelBody>
            ) : (
              <ul className="divide-y divide-border-subtle">
                {freezes.items.map((f) => (
                  <li key={f.id} className={cn("flex items-center gap-3 px-4 py-3", !f.enabled && "opacity-60")}>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{f.name}</span>
                      <span className="block text-xs text-secondary">{freezeWhen(f)}</span>
                      <span className="block text-xs text-muted-foreground">{freezeReach(f, names)}</span>
                    </span>
                    <Switch on={f.enabled} label={`Freeze ${f.name} on`} disabled={!f.can_edit || switching !== null} busy={switching === f.id} onClick={() => toggle(f)} />
                  </li>
                ))}
              </ul>
            )}
            {data.freezes.length > 0 && <PageFooter paging={freezes} noun={["freeze", "freezes"]} pageKey="freezes" shown={freezes.items.length} />}
            <p className="border-t border-border-subtle px-4 py-3 text-xs leading-5 text-secondary">During a freeze a deploy to a scope it holds is refused. A hotfix release still goes out: it waits for an approval first.</p>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function DayCell({ day, today, selected, colors, max, onPick }: { day: CalendarDay; today: boolean; selected: boolean; colors: Record<string, string>; max: number; onPick: () => void }) {
  const total = dayDeploys(day);
  const label = `${dayTitle(day.date)}: ${total} production deploy${total === 1 ? "" : "s"}${day.freezes.length ? `, ${day.freezes.map((b) => `${b.name} ${bandLabel(b)}`).join(", ")}` : ""}${day.held ? `, ${day.held} inside a freeze` : ""}`;

  return (
    <button
      type="button"
      onClick={onPick}
      aria-pressed={selected}
      aria-label={label}
      className={cn(
        "flex min-h-[76px] min-w-0 flex-col items-stretch gap-1 border-b border-r border-border-subtle p-1.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground",
        selected ? "bg-surface-selected ring-1 ring-inset ring-foreground" : day.in_month ? "bg-background hover:bg-surface-hover" : "bg-sidebar opacity-50 hover:opacity-80",
        !selected && day.held > 0 && "ring-1 ring-inset ring-status-bad/50",
      )}
    >
      <span className="flex items-center justify-between">
        <span className={cn("flex h-5 items-center text-xs font-medium", !day.in_month && "text-muted-foreground", selected && "font-semibold", today && "w-5 justify-center rounded-full bg-primary font-semibold text-primary-foreground")}>{dayNumber(day.date)}</span>
        {day.held > 0 && <AlertCircle aria-hidden className="size-3.5 text-status-bad" strokeWidth={2.5} />}
      </span>
      {day.freezes.map((b, i) => (
        <span key={`${b.freeze_id}-${i}`} className="block truncate rounded border border-status-bad/40 bg-status-bad/10 px-1 py-px text-[11px] leading-tight text-status-bad">{b.name} · {bandLabel(b)}</span>
      ))}
      {day.deploys.map((r) => (
        <span key={r.app_id} className="flex items-center gap-1.5 text-[11px] leading-none text-secondary">
          <span aria-hidden className={cn("block h-1.5 rounded-full", colors[r.app_id])} style={{ width: barWidth(r.count, max) }} />
          <span className="font-mono">{r.count}</span>
        </span>
      ))}
    </button>
  );
}
