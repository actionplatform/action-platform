"use client";

import { Hourglass, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import { ListFooter } from "@/components/ui/list-footer";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { type PipelineRunDetail, logDownloadHref, runHref } from "@/lib/ci-kinds";
import { formatDurationMs, relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { useStatusPoll } from "@/lib/use-poll";
import { cn } from "@/lib/utils";
import { ciRunStatus } from "./actions";
import { progressOf, progressSignature } from "./poll";
import { ArtifactsPanel } from "./artifacts-panel";
import { Console } from "./console";
import { AiUnavailable } from "@/features/ai";
import { FixWithAiButton } from "@/features/ai-fix";
import { CiFixPromptButton } from "./fix-prompt";
import { RunBadge } from "./run-badge";
import { StageGraph } from "./stage-graph";
import { TestsPanel } from "./tests-panel";

const REFRESH_MS = 5000;
const FAILED = ["failure", "unstable"];
const TAB = "-mb-px flex h-11 items-center border-b-2 px-3 text-sm";
const TAB_ON = "border-foreground text-foreground";
const TAB_OFF = "border-transparent text-secondary hover:text-foreground";

type Tab = "log" | "tests" | "artifacts" | "details";

export type RunTab = Tab;

type Props = { projectId: string; appId: string; base: string; repositoryUrl: string | null; detail: PipelineRunDetail; tab: Tab; embedded?: boolean; aiFix?: boolean; aiFixUnavailable?: string };

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-secondary">{label}</dt>
      <dd className="mt-0.5 truncate text-[13px]">{children}</dd>
    </div>
  );
}

export function RunView({ projectId, appId, base, repositoryUrl, detail, tab: initial, embedded = false, aiFix = false, aiFixUnavailable }: Props) {
  const { run } = detail;
  const live = run.status === "running" || run.status === "queued";
  const [node, setNode] = useState<string | null>(null);
  const [picked, setPicked] = useState<Tab>(initial);
  const tab = embedded ? picked : initial;
  const stage = detail.stages?.find((s) => s.id === node) ?? null;

  const read = useCallback(() => ciRunStatus(projectId, appId, run.job, run.number), [projectId, appId, run.job, run.number]);
  useStatusPoll({ enabled: live, ms: REFRESH_MS, read, signature: progressSignature, current: progressSignature(progressOf(detail)) });

  const tabs: { id: Tab; label: string; shown: boolean }[] = [
    { id: "log", label: "Log", shown: detail.supports.log },
    { id: "tests", label: "Tests", shown: detail.supports.tests },
    { id: "artifacts", label: "Artifacts", shown: detail.supports.artifacts },
    { id: "details", label: "Parameters and changes", shown: true },
  ];

  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader
          title={<><RunBadge status={run.status} /><span className="font-mono">#{run.number}</span><span className="truncate font-normal text-secondary">{detail.job.label}{detail.job.name && <span className="font-mono"> · {detail.job.name}</span>}</span></>}
          aside={
            <div className="flex items-center gap-3">
              {FAILED.includes(run.status) && <CiFixPromptButton projectId={projectId} appId={appId} job={run.job} number={run.number} />}
              {aiFix && FAILED.includes(run.status) && <FixWithAiButton projectId={projectId} appId={appId} kind="ci_fix_ai" run={run.number} job={run.job} size="sm" />}
              {!aiFix && aiFixUnavailable && FAILED.includes(run.status) && <AiUnavailable reason={`Fix with AI: ${aiFixUnavailable}`} />}
              {live && <span className="inline-flex items-center gap-1.5 text-xs text-secondary"><RefreshCw className="size-3.5 animate-spin" strokeWidth={2} /> Live</span>}
              {embedded && <Link href={runHref(base, run.job, run.number)} className="text-[13px] underline-offset-4 hover:underline">Open the run</Link>}
            </div>
          }
        />
        <PanelBody>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-4">
            <Fact label="Ref"><span className="font-mono">{run.branch ?? "—"}</span></Fact>
            <Fact label="Commit"><span className="font-mono">{run.sha ? run.sha.slice(0, 7) : "—"}</span></Fact>
            <Fact label="Started">{run.startedAt ? relativeTime(run.startedAt) : "—"}</Fact>
            <Fact label="Duration">{formatDurationMs(run.durationMs)}</Fact>
            <Fact label="Started by">{detail.causes.length ? detail.causes.join(" · ") : run.trigger ?? "—"}</Fact>
          </dl>
          {detail.waiting && (
            <p className="mt-3 flex items-center gap-2 text-[13px] text-secondary"><Hourglass className="size-3.5" strokeWidth={2} /> Waiting: {detail.waiting}</p>
          )}
          {detail.pendingInputs && detail.pendingInputs.length > 0 && (
            <ul aria-label="Waiting for input" className="mt-3 space-y-1">
              {detail.pendingInputs.map((i) => (
                <li key={i.id} className="flex items-center gap-2 rounded-md border border-status-warn/40 bg-status-warn/10 px-3 py-2 text-[13px]"><Hourglass className="size-3.5 text-status-warn" strokeWidth={2} /> Waiting for input: {i.message || i.id}</li>
              ))}
            </ul>
          )}
        </PanelBody>
      </Panel>

      {detail.stages && detail.stages.length > 0 && (
        <Panel>
          <PanelHeader title="Stages" description={stage ? <>Log of <span className="font-medium text-foreground">{stage.name}</span> · <button type="button" className="underline underline-offset-4" onClick={() => setNode(null)}>whole console</button></> : "Select a stage to read its log."} />
          <PanelBody><StageGraph stages={detail.stages} selected={node} onSelect={(id) => { setNode(id === node ? null : id); }} /></PanelBody>
        </Panel>
      )}

      <nav aria-label="Run" className="border-b border-border">
        <ul role="tablist" className="flex gap-1">
          {tabs.filter((t) => t.shown).map((t) => (
            <li key={t.id} role="presentation">
              {embedded ? (
                <button type="button" onClick={() => setPicked(t.id)} role="tab" aria-selected={t.id === tab} className={cn(TAB, t.id === tab ? TAB_ON : TAB_OFF)}>{t.label}</button>
              ) : (
                <Link href={runHref(base, run.job, run.number, t.id)} scroll={false} role="tab" aria-selected={t.id === tab} className={cn(TAB, t.id === tab ? TAB_ON : TAB_OFF)}>{t.label}</Link>
              )}
            </li>
          ))}
        </ul>
      </nav>

      {tab === "log" && detail.supports.log && (
        <Console projectId={projectId} appId={appId} job={run.job} number={run.number} node={node} live={live} downloadHref={node ? null : logDownloadHref(projectId, appId, run.job, run.number)} />
      )}
      {tab === "tests" && detail.supports.tests && <TestsPanel projectId={projectId} appId={appId} job={run.job} number={run.number} />}
      {tab === "artifacts" && detail.supports.artifacts && <ArtifactsPanel projectId={projectId} appId={appId} job={run.job} number={run.number} />}
      {tab === "details" && <Details detail={detail} repositoryUrl={repositoryUrl} />}
    </div>
  );
}

function Details({ detail, repositoryUrl }: { detail: PipelineRunDetail; repositoryUrl: string | null }) {
  const params = Object.entries(detail.parameters);
  const changesKey = `changes_${detail.run.job}_${detail.run.number}`;
  const changes = usePaged(detail.changes, changesKey);

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Panel>
        <PanelHeader title="Parameters" />
        {params.length === 0 ? (
          <PanelBody className="text-[13px] text-secondary">This run took no parameters.</PanelBody>
        ) : (
          <dl className="divide-y divide-border-subtle">
            {params.map(([k, v]) => (
              <div key={k} className="flex gap-3 px-4 py-2 text-[13px]"><dt className="w-40 shrink-0 truncate font-mono text-secondary" title={k}>{k}</dt><dd className="min-w-0 break-all font-mono">{v}</dd></div>
            ))}
          </dl>
        )}
      </Panel>
      <Panel>
        <PanelHeader title="Changes" />
        {detail.changes.length === 0 ? (
          <PanelBody className="text-[13px] text-secondary">No new commits in this run.</PanelBody>
        ) : (
          <ul className="divide-y divide-border-subtle">
            {changes.items.map((c) => (
              <li key={c.sha} className="flex min-w-0 items-baseline gap-3 px-4 py-2 text-[13px]">
                {repositoryUrl ? <a href={`${repositoryUrl}/commit/${c.sha}`} target="_blank" rel="noopener noreferrer" className="shrink-0 font-mono hover:underline underline-offset-4">{c.sha.slice(0, 7)}</a> : <span className="shrink-0 font-mono">{c.sha.slice(0, 7)}</span>}
                <span className="min-w-0 flex-1 truncate" title={c.message}>{c.message}</span>
                <span className="shrink-0 text-xs text-secondary">{c.author}</span>
              </li>
            ))}
          </ul>
        )}
        <ListFooter paging={changes} shown={changes.items.length} noun={["commit", "commits"]} pageKey={changesKey} />
      </Panel>
    </div>
  );
}
