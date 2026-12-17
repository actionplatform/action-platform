"use client";

import { Snowflake } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { StickyActions } from "@/components/ui/sticky-actions";
import { cn } from "@/lib/utils";
import { createFreeze } from "./actions";
import { CRITICALITIES, type Criticality, type FreezeDraft, draftProblem } from "./model";

type Option = { id: string; name: string };
type App = { id: string; name: string; project_id: string };

const ORGANIZATION = "";
const SIDE_BY_SIDE = "(min-width: 1280px)";

export function FreezeForm({ id, apps, projects, organization, timezone, onCreated, onCancel }: { id?: string; apps: App[]; projects: Option[]; organization: boolean; timezone: string; onCreated: () => void; onCancel: () => void }) {
  const [draft, setDraft] = useState<FreezeDraft>({ name: "", startsAt: "", endsAt: "", repeat: "none", criticalities: ["high", "critical"], appIds: [], projectId: organization ? ORGANIZATION : projects[0]?.id ?? ORGANIZATION });
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const panel = useRef<HTMLElement>(null);
  const first = useRef<HTMLInputElement>(null);
  const set = (patch: Partial<FreezeDraft>) => setDraft((d) => ({ ...d, ...patch }));
  const choices = apps.filter((a) => !draft.projectId || a.project_id === draft.projectId);

  useEffect(() => {
    const stacked = !window.matchMedia?.(SIDE_BY_SIDE).matches;
    first.current?.focus({ preventScroll: stacked });
    if (stacked) panel.current?.scrollIntoView?.({ block: "start", behavior: "smooth" });
  }, []);

  const toggle = <T extends string>(list: T[], value: T): T[] => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

  const submit = () => {
    const problem = draftProblem(draft);
    if (problem) { setError(problem); return; }
    setError(null);
    start(async () => {
      const r = await createFreeze({
        name: draft.name.trim(),
        starts_at: draft.startsAt,
        ends_at: draft.endsAt,
        repeat: draft.repeat,
        criticalities: draft.criticalities,
        app_ids: draft.appIds.filter((id) => choices.some((a) => a.id === id)),
        project_id: draft.projectId || null,
        enabled: true,
      });
      if (!r.ok) { setError(r.error); return; }
      onCreated();
    });
  };

  const scopes = [...(organization ? [{ value: ORGANIZATION, label: "Every project" }] : []), ...projects.map((p) => ({ value: p.id, label: p.name }))];

  return (
    <Panel ref={panel} id={id} aria-labelledby="new-freeze" className="scroll-mt-20 md:scroll-mt-6">
      <PanelHeader title={<span id="new-freeze" className="flex items-center gap-2"><Snowflake className="size-4 text-secondary" strokeWidth={1.75} /> New freeze</span>} description={`Times are ${timezone}.`} />
      <PanelBody className="@container space-y-3">
        <Field label="Name">
          <Input ref={first} value={draft.name} onChange={(e) => set({ name: e.target.value })} placeholder="Weekend" maxLength={120} />
        </Field>
        <div className="grid gap-3 @md:grid-cols-2">
          <Field label="From">
            <Input type="datetime-local" value={draft.startsAt} onChange={(e) => set({ startsAt: e.target.value })} />
          </Field>
          <Field label="To">
            <Input type="datetime-local" value={draft.endsAt} onChange={(e) => set({ endsAt: e.target.value })} />
          </Field>
        </div>
        <div>
          <span className="mb-1 block text-xs text-secondary">Repeat</span>
          <SegmentedControl<"none" | "weekly"> label="Repeat" value={draft.repeat} onChange={(repeat) => set({ repeat })} options={[{ id: "none", label: "Once" }, { id: "weekly", label: "Every week" }]} />
        </div>
        {scopes.length > 1 && (
          <div>
            <span className="mb-1 block text-xs text-secondary">Applies to</span>
            <Select aria-label="Applies to" value={draft.projectId} options={scopes} onChange={(projectId) => set({ projectId, appIds: [] })} />
          </div>
        )}
        <fieldset>
          <legend className="mb-1 block text-xs text-secondary">Scopes by criticality</legend>
          <div className="flex flex-wrap gap-1.5">
            {CRITICALITIES.map((c) => (
              <Chip key={c} on={draft.criticalities.includes(c)} onClick={() => set({ criticalities: toggle<Criticality>(draft.criticalities, c) })}>{c}</Chip>
            ))}
          </div>
        </fieldset>
        {choices.length > 0 && (
          <fieldset>
            <legend className="mb-1 block text-xs text-secondary">Apps · none picked holds every app</legend>
            <div className="flex flex-wrap gap-1.5">
              {choices.map((a) => (
                <Chip key={a.id} on={draft.appIds.includes(a.id)} onClick={() => set({ appIds: toggle(draft.appIds, a.id) })}>{a.name}</Chip>
              ))}
            </div>
          </fieldset>
        )}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
      <StickyActions className="mx-0 flex flex-wrap justify-end gap-2">
        <Button variant="outline" onClick={onCancel} disabled={pending}>Cancel</Button>
        <Button onClick={submit} loading={pending}>Create freeze</Button>
      </StickyActions>
    </Panel>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-pressed={on} onClick={onClick} className={cn("h-8 rounded-full border px-3 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", on ? "border-foreground bg-primary text-primary-foreground" : "border-border text-secondary hover:text-foreground")}>
      {children}
    </button>
  );
}
