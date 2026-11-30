"use client";

import { Cloud, ExternalLink, ListChecks, Rocket, ShieldCheck, Tag, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActionField, ActionFields, ActionForm, ActionSummary, Running } from "@/components/ui/action-form";
import { Badge } from "@/components/ui/badge";
import { targetsOf } from "./targets";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Hint } from "@/components/ui/hint";
import { Field, Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { DeployResult, Release } from "@/lib/api";
import type { ReadinessRow } from "@/lib/releases";
import type { ApprovalProjectPreview } from "@/lib/v1";
import { ACCEPTS, CRITICALITY, type Criticality, type Scope, shapeOf } from "@/lib/scope-kinds";
import { CriticalityBadge } from "@/features/scopes";
import { relativeTime } from "@/lib/time";
import { useAction } from "@/lib/use-action";
import { deployApprovers, deployJob, scopeStrategies, startDeploy, strategyCatalog } from "@/features/deployments/actions";
import type { AppView } from "@/features/projects";
import { readiness as fetchReadiness } from "@/features/readiness/actions";
import { LiveLog } from "@/features/jobs";
import { RunAlert, summarize } from "./run-alert";
import { FREEZE_CHECK, forceBlocker } from "./force";
import { approverGap, freezePassOf, requestBlocker } from "./freeze-pass";
import { deploymentHref } from "./job-state";
import { type Config, type JsonSchema, type Safety, type StrategyDef, type StrategySupport, DEFAULT_STRATEGY, FALLBACK_SAFETY, FALLBACK_STRATEGIES, configError, defaultsOf, labelOf, rolloutOf, safetyDefaults, safetyError, supportOf } from "./strategies";
import { SafetyFields, SchemaForm, StrategyPicker } from "./strategy-form";

type Outcome = { dryRun: boolean; rows: DeployResult[] };

export function DeployCard({ view, releases: published, liveStages = [], scopes = [], initialTag, initialStage }: { view: AppView; releases: Release[]; liveStages?: string[]; scopes?: Scope[]; initialTag?: string; initialStage?: string }) {
  const router = useRouter();
  const releases = published.filter((r) => !r.component && /^\d/.test(r.version));
  const [stage, setStage] = useState(scopes.find((s) => s.name === initialStage)?.name ?? scopes[0]?.name ?? "");
  const scope = scopes.find((s) => s.name === stage) ?? null;
  const target = targetsOf(view.deploy, stage);
  const [tag, setTag] = useState(releases.find((r) => r.tag === initialTag)?.tag ?? releases[0]?.tag ?? "");
  const version = releases.find((r) => r.tag === tag)?.version ?? "";
  const [dryRun, setDryRun] = useState(false);
  const [force, setForce] = useState(false);
  const [reason, setReason] = useState("");
  const [asked, setAsked] = useState("");
  const [approvers, setApprovers] = useState<ApprovalProjectPreview | null>(null);
  const canForce = !!view.can["project.manage"];
  const [readiness, setReadiness] = useState<ReadinessRow[] | null>(null);
  const dry = useRef(false);
  const approval = useRef<string | null>(null);
  const [strategies, setStrategies] = useState<StrategyDef[]>(FALLBACK_STRATEGIES);
  const [safetySchema, setSafetySchema] = useState<JsonSchema>(FALLBACK_SAFETY);
  const [support, setSupport] = useState<StrategySupport[] | null>(null);
  const [strategy, setStrategy] = useState(DEFAULT_STRATEGY);
  const [config, setConfig] = useState<Config>({});
  const [safety, setSafety] = useState<Safety>(() => safetyDefaults(FALLBACK_SAFETY));

  useEffect(() => {
    let alive = true;
    strategyCatalog().then((r) => {
      if (!alive || !r.ok) return;
      setStrategies(r.data.strategies);
      setSafetySchema(r.data.safety);
      setSafety(safetyDefaults(r.data.safety));
    });
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!stage) { setSupport(null); return; }
    let alive = true;
    setSupport(null);
    scopeStrategies(view.projectId, view.appId, stage).then((r) => { if (alive) setSupport(r.ok ? r.data : null); });
    return () => { alive = false; };
  }, [stage, view.projectId, view.appId]);


  useEffect(() => {
    if (!tag) { setReadiness(null); return; }
    let alive = true;
    setReadiness(null);
    fetchReadiness(view.projectId, view.appId, tag).then((r) => { if (alive) setReadiness(r.ok ? r.data : []); });
    return () => { alive = false; };
  }, [tag, view.projectId, view.appId]);

  useEffect(() => {
    let alive = true;
    deployApprovers(view.projectId).then((r) => { if (alive) setApprovers(r.ok ? r.data : null); });
    return () => { alive = false; };
  }, [view.projectId]);

  useEffect(() => { setForce(false); setReason(""); setAsked(""); }, [tag, stage]);

  const ready = readiness?.find((r) => r.stage === stage) ?? null;
  const blocked = ready?.verdict === "blocked";
  const blockers = ready ? ready.checks.filter((c) => !c.ok && c.severity !== "warning") : [];
  const warnings = ready ? ready.checks.filter((c) => !c.ok && c.severity === "warning") : [];
  const frozen = blockers.some((c) => c.id === FREEZE_CHECK);
  const forceable = blocked && canForce && !frozen;
  const requesting = freezePassOf(ready?.checks) === "hotfix";
  const gap = requesting ? approverGap(approvers, scope?.criticality) : null;
  const forcing = forceable && force;
  const unrequestable = requesting ? requestBlocker({ canRelease: !!view.can["app.release"], gap, reason: forcing ? reason : asked }) : null;

  const poll = useCallback(
    async (job: string) => {
      const r = await deployJob(view.projectId, job);
      if (!r.ok) return r;
      const failed = r.data.results.find((x) => !x.ok);
      return { ok: true as const, data: { status: failed ? "failed" : r.data.status, outcome: { dryRun: dry.current, rows: r.data.results } as Outcome, error: r.data.error ?? failed?.error ?? null } };
    },
    [view.projectId],
  );

  const action = useAction<never, Outcome>({
    run: async () => {
      approval.current = null;
      const r = await startDeploy(view.projectId, view.registryId, stage, dry.current, version, force && !frozen ? reason.trim() : null, rollout, requesting && !dry.current && !forcing ? asked.trim() : null);
      if (r.ok && "approval" in r.data) approval.current = r.data.approval;
      return r;
    },
    poll,
    onStarted: (job) => {
      if (dry.current) return;
      router.push(requesting && approval.current ? `/approvals/${encodeURIComponent(approval.current)}` : deploymentHref(`/projects/${view.projectId}/apps/${view.appId}`, job, approval.current));
    },
    onDone: () => router.refresh(),
  });

  const chosen = strategies.find((s) => s.id === strategy) ?? null;
  const defaults = safetyDefaults(safetySchema);
  const rollout = rolloutOf(strategy, config, safety, defaults);
  const formError = configError(chosen?.config_schema, config) ?? safetyError(safety);

  const pick = useCallback((id: string) => {
    setStrategy(id);
    setConfig(defaultsOf(strategies.find((s) => s.id === id)?.config_schema));
    action.clearOutcome();
  }, [strategies, action]);

  useEffect(() => {
    if (strategy !== DEFAULT_STRATEGY && !supportOf(support, strategy).supported) pick(DEFAULT_STRATEGY);
  }, [support, strategy, pick]);

  const live = liveStages.includes(stage);
  const shape = tag ? shapeOf(tag) : null;
  const refused = !!scope && !!shape && !ACCEPTS[scope.criticality as Criticality]?.includes(shape);
  const forced = forceBlocker({ tag, stage, blocked, frozen, canForce, force, reason });
  const canDeploy = !!target && !!scope && view.can["app.release"] && !!view.repositoryUrl && !!tag && !refused && !forced && !formError;
  const blocker = scopes.length === 0 ? "No scope, no deploy: create one under Scopes." : !target ? "Pick a deploy target in the app Settings first." : !view.can["app.release"] ? "Your role cannot deploy." : !view.repositoryUrl ? "This app has no remote." : releases.length === 0 ? "A deploy ships a release: create one in Releases first." : refused ? `${tag} is a ${shape} release; ${stage} is ${scope!.criticality} and takes ${ACCEPTS[scope!.criticality as Criticality].join(", ")} only.` : formError ? formError : forced ?? unrequestable;
  const timelineHref = `/projects/${view.projectId}/apps/${view.appId}/releases/${encodeURIComponent(tag)}`;

  const launch = (asDryRun: boolean) => {
    dry.current = asDryRun;
    setDryRun(asDryRun);
    action.clearOutcome();
    if (asDryRun) action.execute(); else action.confirm();
  };
  const kind = dryRun ? "Preflight" : "Deploy";
  const okRows = action.result?.rows ?? [];

  return (
    <ActionForm
      title="Deploy"
      aside={target ? <Badge className="font-mono">{target}</Badge> : <Badge>No target</Badge>}
      primary={requesting ? { label: "Request approval", icon: UserCheck, onClick: () => launch(false), disabled: !canDeploy || !!unrequestable, busy: action.busy && !dryRun, busyLabel: "Requesting…" } : { label: `Deploy to ${stage}`, icon: Rocket, onClick: () => launch(false), disabled: !canDeploy, busy: action.busy && !dryRun, busyLabel: "Deploying…" }}
      secondary={{ label: "Run preflight", icon: ListChecks, onClick: () => launch(true), disabled: !canDeploy, busy: action.busy && dryRun, busyLabel: "Checking…" }}
      blocker={action.error ? null : blocker}
      summary={[{ label: "Target", value: target ?? "—" }, { label: "Release", value: tag ? `${tag} · ${shapeOf(tag)}` : "—" }, { label: "Scope", value: scope ? `${scope.name} · ${CRITICALITY[scope.criticality as Criticality]?.label ?? scope.criticality}` : "—" }, { label: "Version", value: version || "—" }, { label: "Strategy", value: labelOf(strategy) }]}
      alerts={
        <>
          {tag && readiness !== null && (
            <div className={`rounded-lg border px-3 py-2 text-[13px] ${blocked ? "border-status-bad/30 bg-status-bad/5" : ready?.verdict === "ok" ? "border-status-ok/30 bg-status-ok/5" : "border-border bg-surface"}`}>
              <div className="flex flex-wrap items-center gap-2">
                <ShieldCheck className={`size-4 ${blocked ? "text-status-bad" : ready?.verdict === "ok" ? "text-status-ok" : "text-secondary"}`} strokeWidth={1.75} />
                <span className="font-medium">
                  {!ready ? `${tag} was not checked for ${stage} yet.` : ready.verdict === "pending" ? `Checking ${tag} for ${stage}…` : blocked ? `${tag} is blocked for ${stage}.` : `${tag} is ready for ${stage}.`}
                </span>
                {ready?.checked_at && <span className="text-secondary">checked {relativeTime(ready.checked_at)}</span>}
                <Link href={timelineHref} className="ml-auto text-secondary underline-offset-4 hover:text-foreground hover:underline">Details</Link>
              </div>
              {blockers.length > 0 && (
                <ul className="mt-2 space-y-1 text-status-bad">
                  {blockers.slice(0, 4).map((c, i) => <li key={`${c.id}-${i}`}><span className="font-mono text-xs">{c.id}</span> — {c.detail}{c.fix && <span className="text-secondary"> · {c.fix}</span>}</li>)}
                </ul>
              )}
              {warnings.length > 0 && !blocked && (
                <ul className="mt-2 space-y-1 text-status-warn">
                  {warnings.slice(0, 3).map((c, i) => <li key={`${c.id}-${i}`}><span className="font-mono text-xs">{c.id}</span> — {c.detail}</li>)}
                </ul>
              )}
              {requesting && view.can["app.release"] && (
                <div className="mt-2 space-y-2">
                  <p className="text-[13px]">A freeze holds {stage}. {tag} is a hotfix release: it can ship once approved. Request approval opens the request and nothing ships until it is approved.</p>
                  {gap ? (
                    <p className="text-[13px] text-status-bad">{gap}</p>
                  ) : forcing ? (
                    <p className="text-[13px] text-secondary">The reason below goes to the approvers too.</p>
                  ) : (
                    <Field label="Reason" hint="Required. The approvers read it on the request.">
                      <Input value={asked} onChange={(e) => setAsked(e.target.value)} maxLength={1000} placeholder="Checkout fails for every card payment since 14:10" />
                    </Field>
                  )}
                </div>
              )}
              {forceable && (
                <label className="mt-2 flex items-center gap-2 text-[13px]">
                  <input type="checkbox" className="size-4 accent-foreground" checked={force} onChange={(e) => setForce(e.target.checked)} />
                  Deploy anyway — I understand the checks failed.
                </label>
              )}
              {forceable && force && (
                <Field label="Reason" hint="Kept on the deployment and in its job.">
                  <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} placeholder="Hotfix for the outage; the failing check is a known false positive" />
                </Field>
              )}
            </div>
          )}
          {live && !action.job && <p className="text-[13px] text-secondary">A deploy to {stage} is running; another one queues and starts when it finishes.</p>}
          {action.busy && action.step === "polling" && <Running label={dryRun ? "Preflight running" : "Deploying"} detail={`${version} → ${stage}`} />}
          {action.job && <LiveLog jobId={action.job} live={action.step === "polling"} title={dryRun ? "Preflight log" : "Deploy log"} />}
          {action.error && <RunAlert tone="danger" title={`${kind} failed`} summary={summarize(action.error)} log={action.error} />}
          {okRows.map((row) => <RunAlert key={row.target} tone="success" title={action.result?.dryRun ? "Preflight passed" : "Deployed"} summary={`${row.target} · ${row.version}${row.url ? ` · ${row.url}` : ""}`} />)}
          {okRows.some((r) => r.url) && (
            <div className="flex flex-wrap gap-3 text-[13px]">
              {okRows.filter((r) => r.url).map((r) => <a key={r.target} href={r.url!} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-secondary hover:text-foreground">{r.url} <ExternalLink className="size-3" strokeWidth={1.75} /></a>)}
            </div>
          )}
        </>
      }
      dialogs={
        <ConfirmDialog open={action.step === "confirming"} onClose={action.cancel} title={requesting ? `Request approval to deploy ${view.name} ${version} to ${stage}?` : `Deploy ${view.name} ${version} to ${stage}?`} confirmLabel={requesting ? "Request approval" : `Deploy ${version}`} pending={action.busy} onConfirm={action.execute}>
          <ActionSummary items={[{ label: "Target", value: target ?? "—" }, { label: "Scope", value: stage }, { label: "Release", value: tag }, { label: "Version", value: version }, { label: "Strategy", value: labelOf(strategy) }]} />
          <p className="mt-4 text-sm text-secondary">{requesting ? "Opens an approval request: the deployment waits until the approvers decide. If the freeze has lifted by now, nothing holds it and it deploys like any other." : "Checks out the tag, builds and runs the target for real on the platform's worker. Run preflight first to check credentials and the template without changing anything."}</p>
        </ConfirmDialog>
      }
    >
      <ActionFields>
        <ActionField label="Release" hint={<Hint text="A deploy always ships a tagged release — the tag is checked out, built and deployed; the working tree never is." />}>
          {releases.length > 0 ? (
            <Select size="lg" mono icon={<Tag className="size-4" strokeWidth={1.75} />} value={tag} onChange={(v) => { setTag(v); action.clearOutcome(); }} options={releases.map((r, i) => ({ value: r.tag, label: r.version, hint: i === 0 ? "latest" : undefined }))} />
          ) : (
            <div className="flex h-[42px] items-center rounded-[7px] border border-dashed border-border px-3 font-mono text-sm text-muted-foreground">No releases yet</div>
          )}
        </ActionField>
        <ActionField label="Scope" hint={<Hint text="Where the release lands. The scope's criticality decides which releases it takes: test and low take candidates, medium and above take stable and hotfix releases." />}>
          {scopes.length > 0 ? (
            <Select size="lg" mono icon={<Cloud className="size-4" strokeWidth={1.75} />} value={stage} onChange={(v) => { setStage(v); action.clearOutcome(); }} options={scopes.map((s) => ({ value: s.name, label: s.name, hint: `${s.kind} · ${CRITICALITY[s.criticality as Criticality]?.label ?? s.criticality}` }))} />
          ) : (
            <div className="flex h-[42px] items-center rounded-[7px] border border-dashed border-border px-3 font-mono text-sm text-muted-foreground">No scopes yet</div>
          )}
          {scope && <div className="mt-1.5 flex items-center gap-2 text-xs text-secondary"><CriticalityBadge value={scope.criticality} className="h-5 px-1.5 text-[11px]" /> accepts {ACCEPTS[scope.criticality as Criticality]?.join(" · ")}</div>}
        </ActionField>
      </ActionFields>
      <section className="space-y-3 border-t border-border-subtle pt-4" aria-label="Deployment strategy">
        <div className="text-sm font-medium">Deployment strategy</div>
        <StrategyPicker strategies={strategies} support={support} value={strategy} onChange={pick} />
        {chosen && Object.keys(chosen.config_schema.properties ?? {}).length > 0 && (
          <SchemaForm schema={chosen.config_schema} value={config} onChange={(v) => { setConfig(v); action.clearOutcome(); }} />
        )}
        <div className="pt-1 text-sm font-medium">Deployment safety</div>
        <SafetyFields schema={safetySchema} value={safety} onChange={(v) => { setSafety(v); action.clearOutcome(); }} />
      </section>
    </ActionForm>
  );
}
