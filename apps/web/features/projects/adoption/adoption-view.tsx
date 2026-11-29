"use client";

import { GitPullRequest } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody } from "@/components/ui/panel";
import { call } from "@/lib/call";
import { installJob, startInstall } from "./actions";
import { type AdoptionRow, changeable, checkBody, fixable, type InstallApp, initialSetting, installBody, type InstallRun, plural, type Setting, selectable, type Step, toOpen } from "./model";
import { ChooseStep, OpenStep, Results, ReviewStep, Running, SettingsStep } from "./steps";
import { Stepper } from "./stepper";
import { type Proposal, type Rationale, settingOf } from "./suggestion";

type Options = { types: { id: string; label: string }[] };
type Job = { id: string; dryRun: boolean; status: string; result: InstallRun | null; error: string | null };

export function AdoptionView({ projectId, rows, canManage, options, only, ai = false, aiReason = null }: { projectId: string; rows: AdoptionRow[]; canManage: boolean; options: Options; only?: string; ai?: boolean; aiReason?: string | null }) {
  const router = useRouter();
  const candidates = useMemo(() => rows.filter(selectable), [rows]);
  const installed = useMemo(() => rows.filter((r) => !selectable(r)), [rows]);
  const pickable = useMemo(() => [...candidates, ...installed.filter(changeable)], [candidates, installed]);
  const defaultType = options.types.find((t) => t.id === "web")?.id ?? options.types[0]?.id ?? "web";
  const [step, setStep] = useState<Step>(1);
  const [picked, setPicked] = useState<Set<string>>(() => new Set([...candidates.filter((r) => r.state !== "failed" && (!only || r.app_id === only)), ...installed.filter((r) => changeable(r) && r.app_id === only)].map((r) => r.app_id)));
  const [edits, setEdits] = useState<Record<string, Partial<Setting>>>({});
  const [rationale, setRationale] = useState<Record<string, Rationale>>({});
  const settings = useMemo(() => Object.fromEntries(pickable.map((r) => [r.app_id, { ...initialSetting(r, defaultType), ...edits[r.app_id] }])), [pickable, defaultType, edits]);
  const [check, setCheck] = useState<Job | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [preview, setPreview] = useState<InstallRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const running = !!job && job.status !== "done" && job.status !== "failed";
  const checking = !!check && check.status !== "done" && check.status !== "failed";
  const chosen = useMemo(() => pickable.filter((r) => picked.has(r.app_id)), [pickable, picked]);
  const already = useMemo(() => new Set(installed.filter(changeable).map((r) => r.app_id)), [installed]);
  const entry = (id: string): InstallApp => ({ id, setting: settings[id], ...(already.has(id) ? { edited: edits[id] ?? {} } : {}) });
  const opening = useMemo(() => toOpen(preview), [preview]);
  const planned = !!preview && !running;
  const opened = !!job && !job.dryRun;

  useEffect(() => {
    if (!job || job.status === "done" || job.status === "failed") return;
    const timer = setInterval(async () => {
      const r = await call(() => installJob(projectId, job.id), (error) => ({ ok: false as const, error }));
      if (!r.ok) return;
      setJob({ ...job, ...r.data });
      if (r.data.status === "done") {
        if (job.dryRun) setPreview(r.data.result);
        else router.refresh();
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [job, projectId, router]);

  useEffect(() => {
    if (!check || check.status === "done" || check.status === "failed") return;
    const timer = setInterval(async () => {
      const r = await call(() => installJob(projectId, check.id), (error) => ({ ok: false as const, error }));
      if (!r.ok) return;
      setCheck({ ...check, ...r.data });
      if (r.data.status === "done") router.refresh();
    }, 2000);
    return () => clearInterval(timer);
  }, [check, projectId, router]);

  const invalidate = () => {
    setPreview(null);
    setJob(null);
    setError(null);
  };

  const run = (dryRun: boolean, apps: InstallApp[]) => start(async () => {
    setError(null);
    const r = await call(() => startInstall(projectId, installBody(apps, dryRun)), (error) => ({ ok: false as const, error }), "The run may have started anyway: reload before trying again.");
    if (r.ok) setJob({ id: r.data.job, dryRun, status: "queued", result: null, error: null });
    else setError(r.error);
  });

  const runCheck = (ids: string[]) => start(async () => {
    setError(null);
    setCheck(null);
    const r = await call(() => startInstall(projectId, checkBody(ids)), (error) => ({ ok: false as const, error }), "The check may have started anyway: reload before trying again.");
    if (r.ok) setCheck({ id: r.data.job, dryRun: true, status: "queued", result: null, error: null });
    else setError(r.error);
  });

  const toggle = (id: string) => { invalidate(); setPicked((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; }); };
  const toggleAll = () => {
    invalidate();
    const choosable = candidates.filter((r) => r.state !== "failed");
    setPicked(choosable.every((r) => picked.has(r.app_id)) ? new Set() : new Set(choosable.map((r) => r.app_id)));
  };
  const change = (id: string, patch: Partial<Setting>) => { invalidate(); setEdits((s) => ({ ...s, [id]: { ...s[id], ...patch } })); };
  const suggest = useCallback((id: string, proposal: Proposal) => {
    const { patch, rationale: why } = settingOf(proposal);
    setPreview(null);
    setJob(null);
    setEdits((s) => ({ ...s, [id]: { ...s[id], ...patch } }));
    setRationale((s) => ({ ...s, [id]: why }));
  }, []);

  const reachable = (to: Step) => !opened && !running && (to < step || (to === 2 && chosen.length > 0) || (to === 3 && planned) || (to === 4 && planned && opening.length > 0));

  const forward = () => {
    if (step === 1) setStep(2);
    else if (step === 2) {
      if (!preview) run(true, chosen.map((r) => entry(r.app_id)));
      setStep(3);
    } else if (step === 3) setStep(4);
    else run(false, opening.map((a) => entry(a.app_id)));
  };

  const label = ["", "Continue to settings", "Preview plans", "Continue", `Open ${plural(opening.length, "pull request")}`][step];
  const blocked = pending || running || checking || (step === 1 && chosen.length === 0) || (step === 2 && chosen.some((r) => fixable(r) && !settings[r.app_id].language)) || (step === 3 && (!planned || opening.length === 0)) || (step === 4 && opening.length === 0);

  if (!canManage) {
    return (
      <div className="space-y-4">
        <ChooseStep projectId={projectId} rows={candidates} installed={installed} picked={picked} canManage={false} checking={false} onToggle={toggle} onAll={toggleAll} onCheck={runCheck} />
        <Panel><PanelBody className="text-sm text-secondary">Opening install pull requests needs a role that manages projects.</PanelBody></Panel>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Stepper step={step} counts={step >= 3 && opening.length > 0 ? opening.length : chosen.length} reachable={reachable} onGo={setStep} />

      {step === 1 && <ChooseStep projectId={projectId} rows={candidates} installed={installed} picked={picked} canManage checking={checking || running} onToggle={toggle} onAll={toggleAll} onCheck={runCheck} />}
      {step === 1 && checking && <Running>Checking: cloning each repository and reading where it stands… This page updates by itself.</Running>}
      {step === 1 && check?.status === "done" && <p role="status" className="text-sm text-secondary">Check finished. The list shows what it found.</p>}
      {step === 1 && check?.status === "failed" && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">The check failed{check.error ? `: ${check.error}` : "."}</div>}
      {step === 2 && <SettingsStep projectId={projectId} apps={chosen} settings={settings} types={options.types} ai={ai} aiReason={aiReason} rationale={rationale} onChange={change} onSuggest={suggest} />}
      {step === 3 && (
        <>
          {running && job?.dryRun && <Running>Cloning each repository and planning the install… This page updates by itself.</Running>}
          {preview && job && <ReviewStep projectId={projectId} jobId={job.id} run={preview} />}
          {planned && opening.length === 0 && <Panel><PanelBody className="text-sm text-secondary">Nothing to open: no app has an install or a settings change to plan. Go back and change the selection or the settings.</PanelBody></Panel>}
        </>
      )}
      {step === 4 && (
        <>
          {!opened && <OpenStep plans={opening} />}
          {running && !job?.dryRun && <Running>Committing and opening the pull requests… This page updates by itself.</Running>}
          {opened && job?.result && <Results run={job.result} />}
        </>
      )}

      {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      {job?.error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{job.error}</div>}

      {!(opened && !running) && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Button variant="outline" disabled={step === 1 || running || opened} onClick={() => setStep((step - 1) as Step)}>Back</Button>
          <Button disabled={blocked} onClick={forward}>{step === 4 && <GitPullRequest className="size-4" strokeWidth={1.75} />}{label}</Button>
        </div>
      )}
    </div>
  );
}
