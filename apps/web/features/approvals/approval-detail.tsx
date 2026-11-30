import { Bot, CircleAlert, CircleCheck, CircleX, Mail, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { cn } from "@/lib/utils";
import type { ApprovalRow } from "@/lib/v1";
import { DecisionForm } from "./decision-form";
import { type Check, approverNote, checkTone, fromNow, kindEffect, kindLabel, policyText, progressText, requesterOf, ruleLabel, shortSha, snapshotOf, stamp, statusOf, verdictText } from "./model";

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
              {approval.project ? <Row label="Project">{approval.project.name}{approval.team ? <span className="text-secondary">, team {approval.team.name}</span> : <span className="text-secondary">, no team</span>}</Row> : <Row label="Team">{approval.team?.name ?? "None"}</Row>}
              {approval.app && <Row label="App">{approval.app.name}</Row>}
              {approval.scope && <Row label="Scope"><span className="font-mono">{approval.scope}</span>{approval.criticality && <span className="text-secondary">, {approval.criticality}</span>}</Row>}
              {approval.version && <Row label="Version"><span className="font-mono">{approval.version}</span></Row>}
              {snap.tag && <Row label="Tag"><span className="font-mono">{snap.tag}</span></Row>}
              {sha && <Row label="Commit"><span className="font-mono" title={snap.sha ?? undefined}>{sha}</span></Row>}
              <Row label="Live now"><span className="font-mono">{snap.liveVersion ?? "nothing deployed"}</span></Row>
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
      </div>
    </div>
  );
}
