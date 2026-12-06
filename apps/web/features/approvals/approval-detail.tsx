import { ArrowRight, Bot, CircleAlert, CircleCheck, CircleX, ExternalLink, Mail, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { cn } from "@/lib/utils";
import type { ApprovalRow } from "@/lib/v1";
import { DecisionForm } from "./decision-form";
import { type Check, type DiffRow, type Snapshot, approverNote, changeOf, checkTone, fromNow, isDeploy, kindEffect, kindLabel, mergeOf, policyText, progressText, releaseOf, requesterOf, ruleLabel, runOutcomeOf, shortSha, snapshotOf, stamp, statusOf, timelineOf, verdictText, whereOf } from "./model";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-secondary">{label}</dt>
      <dd className="min-w-0 [overflow-wrap:anywhere]">{children}</dd>
    </>
  );
}

function When({ iso, now }: { iso: string; now: number }) {
  return <time dateTime={iso} title={stamp(iso)} suppressHydrationWarning>{fromNow(iso, now)}</time>;
}

function CheckIcon({ check }: { check: Check }) {
  const tone = checkTone(check);
  if (tone === "success") return <CircleCheck role="img" aria-label="Passed" className="mt-0.5 size-4 shrink-0 text-status-ok" strokeWidth={2} />;
  if (tone === "warning") return <TriangleAlert role="img" aria-label="Warning" className="mt-0.5 size-4 shrink-0 text-status-warn" strokeWidth={2} />;
  return <CircleX role="img" aria-label="Failed" className="mt-0.5 size-4 shrink-0 text-status-bad" strokeWidth={2} />;
}

export function ApprovalDetail({ approval, now = Date.now() }: { approval: ApprovalRow; now?: number }) {
  const status = statusOf(approval.status);
  const snap = snapshotOf(approval.snapshot);
  const sha = shortSha(snap.sha);
  const deploy = isDeploy(approval.kind);
  const where = whereOf(approval);
  const outcome = runOutcomeOf(approval.kind, approval.snapshot);
  const timeline = timelineOf(approval.events);

  return (
    <div className="flex flex-wrap items-start gap-5">
      <div className="flex min-w-0 flex-[3_1_520px] flex-col gap-4">
        <Panel aria-labelledby="approval-title">
          <PanelBody className="space-y-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-secondary">{kindLabel(approval.kind)}</span>
                <Badge tone={status.tone}>{status.label}</Badge>
              </div>
              <h2 id="approval-title" className="text-lg font-semibold [overflow-wrap:anywhere]">{approval.title}</h2>
              <p className="text-sm text-secondary">{kindEffect(approval.kind)}</p>
            </div>
            <dl className="grid grid-cols-[minmax(96px,140px)_minmax(0,1fr)] gap-x-4 gap-y-2.5 text-sm">
              <Row label={where.label}>{where.value}{where.team ? <span className="text-secondary">, team {where.team}</span> : approval.project ? <span className="text-secondary">, no team</span> : null}</Row>
              {approval.app && <Row label="App">{approval.app.name}</Row>}
              {approval.scope && <Row label="Scope"><span className="font-mono">{approval.scope}</span>{approval.criticality && <span className="text-secondary">, {approval.criticality}</span>}</Row>}
              {approval.version && <Row label="Version"><span className="font-mono">{approval.version}</span></Row>}
              {deploy && snap.tag && <Row label="Tag"><span className="font-mono">{snap.tag}</span></Row>}
              {deploy && sha && <Row label="Commit"><span className="font-mono" title={snap.sha ?? undefined}>{sha}</span></Row>}
              {deploy && snap.reason && <Row label="Hotfix reason"><span className="break-words">{snap.reason}</span></Row>}
              {deploy && <Row label="Live now"><span className="font-mono">{snap.liveVersion ?? "nothing deployed"}</span></Row>}
              <Row label="Requested by"><span className="inline-flex items-center gap-1.5">{approval.agent && <Bot aria-hidden className="size-4 text-secondary" strokeWidth={1.75} />}{requesterOf(approval)}</span></Row>
              <Row label="Requested"><When iso={approval.created_at} now={now} /></Row>
              {approval.status === "pending" && <Row label="Expires"><When iso={approval.expires_at} now={now} /></Row>}
              {approval.decided_at && <Row label="Decided"><When iso={approval.decided_at} now={now} /></Row>}
              <Row label="E-mail">{approval.emailed_at ? <span className="inline-flex items-center gap-1.5"><Mail aria-hidden className="size-4 text-secondary" strokeWidth={1.75} />sent <When iso={approval.emailed_at} now={now} /></span> : <span className="text-secondary">not sent</span>}</Row>
              <Row label="Policy">{policyText(approval.policy)}</Row>
            </dl>
            {approval.reason && approval.status !== "pending" && (
              <p className="flex gap-2 rounded-md border border-border bg-background px-3 py-2.5 text-sm">
                <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-status-warn" strokeWidth={2} />
                <span>{approval.reason}</span>
              </p>
            )}
          </PanelBody>
        </Panel>

        {deploy && <DeployPanels snap={snap} />}
        {approval.kind === "release" && <ReleasePanel approval={approval} />}
        {approval.kind === "merge" && <MergePanel approval={approval} />}
        {(approval.kind === "team_membership" || approval.kind === "app_settings" || approval.kind === "repo_settings") && <ChangePanel approval={approval} />}
        {outcome && (
          <Panel aria-labelledby="approval-outcome">
            <PanelHeader title={<span id="approval-outcome">Outcome</span>} aside={<Badge tone={outcome.tone}>{outcome.label}</Badge>} />
            <PanelBody className="space-y-1 text-sm">
              {outcome.detail && <p className="break-words">{outcome.detail}</p>}
              {outcome.job && <p className="text-xs text-secondary">Job <span className="font-mono">{outcome.job}</span></p>}
            </PanelBody>
          </Panel>
        )}
      </div>

      <div className="flex min-w-0 flex-[2_1_320px] flex-col gap-4">
        <Panel aria-labelledby="approval-decide">
          <PanelHeader title={<span id="approval-decide">Decision</span>} aside={<span className="text-xs text-secondary">{progressText(approval)}</span>} />
          <PanelBody>
            <DecisionForm approval={approval} />
          </PanelBody>
        </Panel>

        <Panel aria-labelledby="approval-approvers">
          <PanelHeader title={<span id="approval-approvers">Approvers</span>} description={approval.escalated ? "No team owns this project: it went to the organization's owners and admins." : undefined} />
          {approval.approvers.length === 0 ? (
            <PanelBody className="text-sm text-secondary">The policy resolved to nobody: this request stays blocked until it expires.</PanelBody>
          ) : (
            <ul className="divide-y divide-border-subtle">
              {approval.approvers.map((a) => {
                const note = approverNote(a, approval.requested_by?.user_id);
                return (
                  <li key={a.user_id} className={cn("flex items-start gap-3 px-4 py-3", !a.eligible && "opacity-70")}>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{a.name || a.user_id}</span>
                      <span className="block text-xs text-secondary">{a.rules.map(ruleLabel).join(", ")}</span>
                      {note && <span className="block text-xs text-muted-foreground">{note}</span>}
                    </span>
                    {a.decision ? <Badge tone={a.decision === "approved" ? "success" : "danger"}>{a.decision === "approved" ? "Approved" : "Rejected"}</Badge> : <Badge>No answer</Badge>}
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>

        <Panel aria-labelledby="approval-decisions">
          <PanelHeader title={<span id="approval-decisions">Decisions</span>} />
          {approval.decisions.length === 0 ? (
            <PanelBody className="text-sm text-secondary">Nobody has decided yet.</PanelBody>
          ) : (
            <ul className="divide-y divide-border-subtle">
              {approval.decisions.map((d, i) => (
                <li key={`${d.user_id}-${i}`} className="space-y-1 px-4 py-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={d.decision === "approved" ? "success" : "danger"}>{d.decision === "approved" ? "Approved" : "Rejected"}</Badge>
                    <span className="font-medium">{d.name ?? d.user_id}</span>
                    <span className="text-xs text-secondary"><When iso={d.at} now={now} />{d.via ? `, via ${d.via}` : ""}</span>
                  </div>
                  {d.note && <p className="whitespace-pre-wrap break-words text-secondary">{d.note}</p>}
                </li>
              ))}
            </ul>
          )}
        </Panel>

        {timeline.length > 0 && (
          <Panel aria-labelledby="approval-timeline">
            <PanelHeader title={<span id="approval-timeline">Timeline</span>} />
            <ol className="divide-y divide-border-subtle">
              {timeline.map((e) => (
                <li key={e.key} className="space-y-1 px-4 py-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={e.tone}><span data-event>{e.label}</span></Badge>
                    <span className="text-xs text-secondary"><When iso={e.at} now={now} /></span>
                  </div>
                  {e.detail && <p className="break-words text-secondary">{e.detail}</p>}
                  {e.job && <p className="text-xs text-secondary">Job <span className="font-mono">{e.job}</span></p>}
                </li>
              ))}
            </ol>
          </Panel>
        )}
      </div>
    </div>
  );
}

function DeployPanels({ snap }: { snap: Snapshot }) {
  return (
    <>
      <Panel aria-labelledby="approval-readiness">
        <PanelHeader title={<span id="approval-readiness">Readiness</span>} aside={snap.readiness && <Badge tone={snap.readiness.verdict === "ok" ? "success" : snap.readiness.verdict === "blocked" ? "danger" : "neutral"}>{verdictText(snap.readiness.verdict)}</Badge>} />
        <PanelBody className="text-sm">
          {!snap.readiness || snap.readiness.checks.length === 0 ? (
            <p className="text-secondary">No readiness check was recorded for this release and scope.</p>
          ) : (
            <ul className="space-y-2">
              {snap.readiness.checks.map((c, i) => (
                <li key={`${c.id}-${i}`} className="flex gap-2.5 leading-5">
                  <CheckIcon check={c} />
                  <span className="min-w-0">
                    <span className="font-mono text-xs">{c.id}</span>
                    {c.detail && <span className="text-secondary">: {c.detail}</span>}
                    {!c.ok && c.fix && <span className="block text-xs text-muted-foreground">{c.fix}</span>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </PanelBody>
      </Panel>

      <Panel aria-labelledby="approval-dry-run">
        <PanelHeader title={<span id="approval-dry-run">Dry run</span>} />
        <PanelBody className="text-sm">
          {!snap.dryRun || snap.dryRun.length === 0 ? (
            <p className="text-secondary">The dry run has not finished yet. The request opens for a decision once it has.</p>
          ) : (
            <ul className="divide-y divide-border-subtle">
              {snap.dryRun.map((r, i) => (
                <li key={`${r.target}-${i}`} className="space-y-1 py-2 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={r.ok ? "success" : "danger"}>{r.ok ? "Passed" : "Failed"}</Badge>
                    <span className="font-medium">{r.target}</span>
                    {r.version && <span className="font-mono text-xs text-secondary">{r.version}</span>}
                  </div>
                  {r.error && <p className="break-words text-secondary">{r.error}</p>}
                </li>
              ))}
            </ul>
          )}
        </PanelBody>
      </Panel>
    </>
  );
}

function Pending() {
  return <p className="text-secondary">The dry run has not finished yet. The request opens for a decision once it has.</p>;
}

function ReleasePanel({ approval }: { approval: ApprovalRow }) {
  const r = releaseOf(approval.snapshot);
  const sha = shortSha(r.sha);
  return (
    <Panel aria-labelledby="approval-release">
      <PanelHeader title={<span id="approval-release">Release</span>} aside={r.next && <Badge>{r.prerelease ? "Pre-release" : "Stable"}</Badge>} />
      <PanelBody className="space-y-4 text-sm">
        {!r.next ? <Pending /> : (
          <>
            <dl className="grid grid-cols-[minmax(96px,140px)_minmax(0,1fr)] gap-x-4 gap-y-2.5">
              <Row label="Version"><span className="inline-flex flex-wrap items-center gap-1.5 font-mono">{r.current && <><span className="text-secondary">{r.current}</span><ArrowRight role="img" aria-label="to" className="size-3.5 text-secondary" strokeWidth={1.75} /></>}<span>{r.next}</span></span></Row>
              {r.branch && <Row label="Branch"><span className="font-mono">{r.branch}</span></Row>}
              {sha && <Row label="Commit"><span className="font-mono" title={r.sha ?? undefined}>{sha}</span></Row>}
            </dl>
            <div className="space-y-1">
              <div className="text-xs text-secondary">Changelog</div>
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-md border border-border bg-background p-3 font-mono text-xs">{r.changelog || "No conventional commits since the last tag."}</pre>
            </div>
            {r.steps.length > 0 && (
              <div className="space-y-1">
                <div className="text-xs text-secondary">Steps</div>
                <ol className="list-decimal space-y-1 pl-5">
                  {r.steps.map((step, i) => <li key={`${step}-${i}`} className="break-words">{step}</li>)}
                </ol>
              </div>
            )}
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

function MergePanel({ approval }: { approval: ApprovalRow }) {
  const m = mergeOf(approval.snapshot);
  const sha = shortSha(m.sha);
  return (
    <Panel aria-labelledby="approval-merge">
      <PanelHeader title={<span id="approval-merge">Pull request</span>} aside={m.ok !== null && <Badge tone={m.ok ? "success" : "danger"}>{m.ok ? "Mergeable" : "Blocked"}</Badge>} />
      <PanelBody className="space-y-4 text-sm">
        {m.number === null ? <Pending /> : (
          <>
            <dl className="grid grid-cols-[minmax(96px,140px)_minmax(0,1fr)] gap-x-4 gap-y-2.5">
              <Row label="Number">{m.url ? <a href={m.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 hover:underline underline-offset-4">#{m.number}<ExternalLink aria-hidden className="size-3.5 text-secondary" strokeWidth={1.75} /></a> : `#${m.number}`}</Row>
              {m.head && m.base && <Row label="Branches"><span className="inline-flex flex-wrap items-center gap-1.5 font-mono">{m.head}<ArrowRight role="img" aria-label="into" className="size-3.5 text-secondary" strokeWidth={1.75} />{m.base}</span></Row>}
              {sha && <Row label="Head commit"><span className="font-mono" title={m.sha ?? undefined}>{sha}</span></Row>}
              {m.method && <Row label="Method">{m.method}</Row>}
            </dl>
            {m.problems.length > 0 ? (
              <ul className="space-y-2">
                {m.problems.map((p, i) => (
                  <li key={`${p}-${i}`} className="flex gap-2.5 leading-5">
                    <CircleX role="img" aria-label="Problem" className="mt-0.5 size-4 shrink-0 text-status-bad" strokeWidth={2} />
                    <span className="min-w-0 break-words">{p}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-secondary">The dry run found nothing that stops the merge.</p>
            )}
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

function ChangePanel({ approval }: { approval: ApprovalRow }) {
  const c = changeOf(approval.snapshot);
  return (
    <Panel aria-labelledby="approval-change">
      <PanelHeader title={<span id="approval-change">Change</span>} description={c.label} />
      <PanelBody className="space-y-4 text-sm">
        {c.subject.length > 0 && (
          <dl className="grid grid-cols-[minmax(96px,140px)_minmax(0,1fr)] gap-x-4 gap-y-2.5">
            {c.subject.map((s) => <Row key={s.label} label={s.label}>{s.value}</Row>)}
          </dl>
        )}
        <Diff rows={c.rows} />
      </PanelBody>
    </Panel>
  );
}

function Diff({ rows }: { rows: DiffRow[] }) {
  return (
    <div className="overflow-hidden rounded-md border border-border">
      <div className="hidden grid-cols-[minmax(96px,1fr)_minmax(0,2fr)_minmax(0,2fr)] gap-3 border-b border-border-subtle px-3 py-2 text-xs text-secondary sm:grid">
        <span>Field</span><span>Before</span><span>After</span>
      </div>
      <ul className="divide-y divide-border-subtle">
        {rows.map((r) => (
          <li key={r.key} data-changed={r.changed || undefined} className={cn("grid grid-cols-1 gap-1 px-3 py-2 sm:grid-cols-[minmax(96px,1fr)_minmax(0,2fr)_minmax(0,2fr)] sm:gap-3", r.changed && "bg-surface-hover")}>
            <span className={cn("font-mono text-xs", r.changed ? "text-foreground" : "text-secondary")}>{r.key}{r.changed && <span className="sr-only"> (changed)</span>}</span>
            <span className="min-w-0 [overflow-wrap:anywhere]"><span className="text-xs text-secondary sm:hidden">Before: </span>{r.before ?? <span className="text-muted-foreground">none</span>}</span>
            <span className={cn("min-w-0 [overflow-wrap:anywhere]", r.changed && "font-medium")}><span className="text-xs font-normal text-secondary sm:hidden">After: </span>{r.after ?? <span className="text-muted-foreground">none</span>}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
