"use client";

import { ExternalLink, RefreshCw, Settings2, ShieldCheck, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { HeldNotice } from "@/components/ui/held-notice";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { type Segment, SegmentedControl } from "@/components/ui/segmented";
import { Table, TBody, Td, Th, Tr } from "@/components/ui/table";
import { useJobLog } from "@/features/jobs";
import type { HeldResult } from "@/lib/held";
import type { Protection, RuleMode } from "@/lib/protection";
import type { Held } from "@/lib/types";
import { relativeTime } from "@/lib/time";
import { applyProtection, checkProtection, readProtection, setProtection } from "./actions";
import { MODE_LABEL, MODE_TONE, type Setting, enforceOf, settingOf, summaryOf, unavailableOf, weakens } from "./model";

const PART_CLASS = "rounded-md border px-2 py-0.5 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

const LOCKED = "Turning enforcement off needs a maintainer, an admin or an owner";

const COLUMNS = [{ width: 30 }, { width: 22 }, { width: 48, hideBelow: "md" as const }];

export function ProtectionPanel({ projectId, appId, initial, canEdit, canDisable }: { projectId: string; appId: string; initial: Protection; canEdit: boolean; canDisable: boolean }) {
  const router = useRouter();
  const [protection, setState] = useState(initial);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [held, setHeld] = useState<Held | null>(null);
  const [pending, start] = useTransition();
  const [filter, setFilter] = useState<RuleMode | null>(null);
  const [busy, setBusy] = useState<"setting" | "apply" | "check" | null>(null);
  const [job, setJob] = useState<string | null>(null);
  const applying = useJobLog(job, !!job);
  const setting = settingOf(protection);
  const summary = summaryOf(protection);
  const state = protection.state;
  const defaultLabel = `Organization default: ${protection.organization_default ? "on" : "off"}`;
  const unavailable = protection.enforce && unavailableOf(state);

  const run = (kind: "setting" | "apply" | "check", action: () => Promise<HeldResult<Protection>>, done: (p: Protection) => string) => {
    setBusy(kind);
    setError(null);
    setNotice(null);
    setHeld(null);
    start(async () => {
      const r = await action();
      setBusy(null);
      if (!r.ok) { setError(r.error); return; }
      if ("held" in r) { setHeld(r.held); return; }
      setState(r.data);
      setNotice(done(r.data));
      setJob(r.data.job_id ?? null);
      router.refresh();
    });
  };

  useEffect(() => {
    if (!job || !applying.finished) return;
    let alive = true;
    readProtection(projectId, appId).then((r) => {
      if (!alive) return;
      setJob(null);
      if (!r.ok) { setError(r.error); return; }
      setState(r.data);
      setNotice(applying.status === "done" && !r.data.state?.error ? "Applied on the code host." : "Not applied — the reason is above.");
      router.refresh();
    });
    return () => { alive = false; };
  }, [job, applying.finished, applying.status, projectId, appId, router]);

  const progress = !job ? null : applying.noWorker ? "Queued — no worker is taking this kind of job yet." : applying.status === "running" ? "Applying on the code host…" : "Queued — it runs in a moment.";

  const locked = (next: Setting) => !canDisable && next !== setting && weakens(protection, next);

  const settings: Segment<Setting>[] = [{ id: "default", label: "Organization default", hint: protection.organization_default ? "on" : "off" }, { id: "on", label: "On" }, { id: "off", label: "Off" }];
  const options = settings.map((o) => (locked(o.id) ? { ...o, disabled: true, title: LOCKED } : o));

  const change = (next: Setting) => {
    if (next === setting || pending || locked(next)) return;
    run("setting", () => setProtection(projectId, appId, enforceOf(next)), (p) => (p.enforce ? (p.job_id ? "Saved — enforced. The rules are applied on the code host in the background." : "Saved — enforced.") : "Saved — no longer enforced. The rules already on the host stay until removed there."));
  };

  return (
    <Panel>
      <PanelHeader
        title={<><ShieldCheck className="size-4 text-secondary" strokeWidth={1.75} /> Branch protection</>}
        description="Git-flow enforced by the code host itself: no direct push, force push or deletion on the protected branches, merges only through a pull request whose checks pass. Each rule below says whether the host enforces it, and who may still push."
        aside={<Badge tone={summary.tone}>{summary.label}</Badge>}
      />
      <PanelBody className="space-y-4 text-sm">
        <div className="space-y-1.5">
          {unavailable ? <PlanUnavailable /> : (
            <>
              <div className="text-xs text-secondary">Enforce on the code host</div>
              {canEdit ? (
                <>
                  <SegmentedControl<Setting> label="Enforce branch protection" value={setting} onChange={change} options={options} />
                  {options.some((o) => o.disabled) && <p className="text-[13px] text-secondary">{LOCKED}.</p>}
                </>
              ) : (
                <p>{setting === "default" ? defaultLabel : setting === "on" ? "On" : "Off"}</p>
              )}
              {summary.parts && state ? (
                <div className="flex flex-wrap items-center gap-1.5 text-[13px] text-secondary">
                  <span>{state.rules.length} {state.rules.length === 1 ? "rule" : "rules"}</span>
                  {summary.parts.map((p) => (
                    <button key={p.mode} type="button" aria-pressed={filter === p.mode} onClick={() => setFilter(filter === p.mode ? null : p.mode)} className={`${PART_CLASS} ${filter === p.mode ? "border-foreground text-foreground" : "border-border hover:bg-surface-hover"}`}>{p.text}</button>
                  ))}
                </div>
              ) : (
                <p className="text-[13px] text-secondary">{summary.detail}</p>
              )}
            </>
          )}
          {busy === "setting" && <p className="text-[13px] text-secondary">Saving…</p>}
          {notice && <p role="status" className="text-[13px] text-foreground">{notice}</p>}
          {held && <HeldNotice held={held} className="mt-2" />}
          {progress && <p aria-live="polite" className="text-[13px] text-secondary">{progress}</p>}
          {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
          {state?.error && state.fix && <FixLink label={state.fix.label} url={state.fix.url} />}
        </div>

        {state && (
          <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><dt className="text-xs text-secondary">Protected branches</dt><dd className="mt-0.5 font-mono">{state.branches.join(", ") || "—"}</dd></div>
            <div><dt className="text-xs text-secondary">Required checks</dt><dd className="mt-0.5 truncate font-mono" title={state.checks.join(", ")}>{state.checks.join(", ") || "none"}</dd></div>
            <div><dt className="text-xs text-secondary">May push</dt><dd className="mt-0.5 truncate">{state.bypass ?? "—"}</dd></div>
          </dl>
        )}

        {state && !unavailable && state.rules.length > 0 && (
          <div className="-mx-4 border-y border-border-subtle">
            <Table columns={COLUMNS} aria-label="Rules on the code host">
              <thead><tr><Th>Rule</Th><Th>State</Th><Th hideBelow="md">Detail</Th></tr></thead>
              <TBody>
                {state.rules.filter((r) => filter === null || r.mode === filter).map((r) => (
                  <Tr key={r.rule}>
                    <Td className="truncate" title={r.label}>{r.label}</Td>
                    <Td><Badge tone={MODE_TONE[r.mode as RuleMode] ?? "neutral"}>{MODE_LABEL[r.mode as RuleMode] ?? r.mode}</Badge></Td>
                    <Td hideBelow="md" className="truncate text-secondary" title={r.detail}>{r.detail}</Td>
                  </Tr>
                ))}
              </TBody>
            </Table>
          </div>
        )}

        {state && state.drift.length > 0 && (
          <ul className="space-y-1 text-[13px]">
            {state.drift.map((d) => <li key={d} className="flex gap-2"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" strokeWidth={1.75} aria-hidden />{d}</li>)}
            {state.changed_by && <li className="text-secondary">Last changed on the host by {state.changed_by}.</li>}
          </ul>
        )}

        <div className="flex flex-wrap items-center gap-3">
          {canEdit && !unavailable && <Button size="sm" loading={busy === "apply" || !!job} disabled={pending || !!job} onClick={() => run("apply", () => applyProtection(projectId, appId), () => "Queued — the rules are applied on the code host in the background.")}>Apply now</Button>}
          <Button size="sm" variant="outline" loading={busy === "check"} disabled={pending} onClick={() => run("check", () => checkProtection(projectId, appId), () => "Read from the code host just now.")}><RefreshCw className="size-3.5" strokeWidth={1.75} /> {unavailable ? "Check again" : "Check host"}</Button>
          <span className="text-[13px] text-secondary">
            {protection.checked_at ? `Checked ${relativeTime(protection.checked_at)}` : "Never checked"}
            {protection.applied_at ? ` · applied ${relativeTime(protection.applied_at)}` : ""}
          </span>
        </div>
      </PanelBody>
    </Panel>
  );
}

function PlanUnavailable() {
  return (
    <div className="space-y-2 rounded-md border border-border p-3 text-[13px]">
      <p className="text-foreground">Not available: private repositories on GitHub Free can&apos;t have rulesets.</p>
      <p className="text-secondary">To enforce git-flow on the host, either:</p>
      <ul className="list-disc space-y-1 pl-5 text-secondary">
        <li>make the repository public;</li>
        <li>upgrade the organization to GitHub Team;</li>
        <li>or keep platform checks only: the gitflow and conventional-commit CI checks still run, but direct pushes are not blocked.</li>
      </ul>
    </div>
  );
}

const FIX_CLASS = "inline-flex h-8 items-center gap-1.5 rounded-md border border-border px-3 text-[13px] text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

function FixLink({ label, url }: { label: string; url: string }) {
  if (url.startsWith("/")) return <Link href={url} className={FIX_CLASS}><Settings2 className="size-3.5" strokeWidth={1.75} aria-hidden />{label}</Link>;
  return <a href={url} target="_blank" rel="noreferrer" className={FIX_CLASS}><ExternalLink className="size-3.5" strokeWidth={1.75} aria-hidden />{label}</a>;
}
