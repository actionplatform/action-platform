import { ExternalLink, RefreshCw } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageFooter } from "@/components/ui/data-table";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { AiSuggestion, AiUnavailable } from "@/features/ai";
import { CARD_PER, CARD_PER_PAGE } from "@/lib/page";
import { usePaged } from "@/lib/use-paged";
import { AdoptionPromptButton } from "./adoption-prompt";
import { type AdoptionRow, changeable, checkedAgo, fixable, type InstallResult, type InstallRun, plural, type Setting, stateLabel } from "./model";
import { type Proposal, ProposalView, proposalOf, type Rationale, Why } from "./suggestion";

export const CI = [
  { value: "", label: "Detect CI" },
  { value: "github", label: "GitHub Actions" },
  { value: "gitlab", label: "GitLab CI" },
  { value: "jenkins", label: "Jenkins" },
  { value: "bitbucket", label: "Bitbucket Pipelines" },
  { value: "none", label: "No CI files" },
];

export const LANGUAGES = [
  { value: "", label: "Detect language" },
  ...["python", "node", "go", "php", "java", "kotlin", "rust", "ruby", "csharp", "elixir", "swift", "scala", "shell"].map((l) => ({ value: l, label: l })),
  { value: "none", label: "No language" },
];

const KEEP = "Keep current";

function keepable(options: { value: string; label: string }[], installed: boolean): { value: string; label: string }[] {
  return installed ? options.map((o) => (o.value === "" ? { ...o, label: KEEP } : o)) : options;
}

function declared(r: AdoptionRow): string {
  return [r.type && `type ${r.type}`, r.language != null && `language ${r.language || "none"}`, r.ci && `CI ${r.ci}`].filter(Boolean).join(" · ");
}

export function ChooseStep({ projectId, rows, installed, picked, canManage, checking, onToggle, onAll, onCheck }: { projectId: string; rows: AdoptionRow[]; installed: AdoptionRow[]; picked: Set<string>; canManage: boolean; checking: boolean; onToggle: (id: string) => void; onAll: () => void; onCheck: (ids: string[]) => void }) {
  const choosable = rows.filter((r) => r.state !== "failed");
  const candidatePage = usePaged(rows, "apps");
  const installedPage = usePaged(installed, "installed");
  const all = choosable.length > 0 && choosable.every((r) => picked.has(r.app_id));
  return (
    <div className="space-y-3">
      <Panel>
        <PanelHeader
          title={`Apps · ${rows.length}`}
          description="Where each app stands, as the last check or install run found it."
          aside={canManage && (
            <div className="flex items-center gap-3">
              {choosable.length > 0 && <button type="button" className="text-xs text-secondary hover:text-foreground" onClick={onAll}>{all ? "Clear" : "Select all"}</button>}
              <Button variant="outline" size="sm" disabled={checking} loading={checking} onClick={() => onCheck([])}>{!checking && <RefreshCw className="size-3.5" strokeWidth={1.75} />}Check all again</Button>
            </div>
          )}
        />
        <ul className="divide-y divide-border">
          {rows.length === 0 && <li className="px-4 py-6 text-center text-sm text-secondary">{installed.length > 0 ? "Every app is already on the platform." : "No apps to install on."}</li>}
          {candidatePage.items.map((r) => {
            const state = stateLabel(r);
            const failed = r.state === "failed" && !fixable(r);
            return (
              <li key={r.app_id} className="flex items-start gap-3 px-4 py-3">
                {canManage && <input id={`adopt-${r.app_id}`} type="checkbox" aria-label={`Select ${r.name}`} className="mt-1 size-4 shrink-0 accent-foreground disabled:opacity-40" checked={picked.has(r.app_id)} disabled={failed} onChange={() => onToggle(r.app_id)} />}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-sm font-medium">
                    <Link href={`/projects/${projectId}/apps/${r.app_id}`} className="hover:underline underline-offset-4">{r.name}</Link>
                    <Badge tone={state.tone} className="max-w-full whitespace-normal break-words text-left" title={state.label}>{state.label}</Badge>
                  </div>
                  <div className="mt-0.5 text-[13px] text-secondary">{[r.language && `language ${r.language}`, r.ci && `CI ${r.ci}`, r.version && `version ${r.version}`].filter(Boolean).join(" · ") || (r.checked_at ? "" : "Not checked yet")}{checkedAgo(r.checked_at) && <span suppressHydrationWarning>{r.language || r.ci || r.version ? " · " : ""}{checkedAgo(r.checked_at)}</span>}</div>
                </div>
                {canManage && <Button variant="ghost" size="sm" disabled={checking} aria-label={`Check ${r.name} again`} onClick={() => onCheck([r.app_id])}>Check</Button>}
              </li>
            );
          })}
        </ul>
        {rows.length > 0 && <PageFooter paging={candidatePage} noun={["app", "apps"]} pageKey="apps" shown={candidatePage.items.length} />}
      </Panel>
      {installed.length > 0 && (
        <details className="group rounded-lg border border-border">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium">Already on the platform · {installed.length}{canManage && installed.some(changeable) && <span className="font-normal text-secondary"> · select one to change its settings</span>}</summary>
          <ul className="divide-y divide-border border-t border-border">
            {installedPage.items.map((r) => {
              const state = stateLabel(r);
              return (
                <li key={r.app_id} className="flex items-start gap-3 px-4 py-3">
                  {canManage && changeable(r) && <input id={`adopt-${r.app_id}`} type="checkbox" aria-label={`Change the settings of ${r.name}`} className="mt-1 size-4 shrink-0 accent-foreground" checked={picked.has(r.app_id)} onChange={() => onToggle(r.app_id)} />}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 text-sm font-medium">
                      <Link href={`/projects/${projectId}/apps/${r.app_id}`} className="hover:underline underline-offset-4">{r.name}</Link>
                      <Badge tone={state.tone} className="max-w-full truncate" title={state.label}>{state.label}</Badge>
                      {checkedAgo(r.checked_at) && <span className="text-[13px] font-normal text-secondary" suppressHydrationWarning>{checkedAgo(r.checked_at)}</span>}
                      {r.pull_request?.url && <a href={r.pull_request.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[13px] text-secondary hover:text-foreground"><ExternalLink className="size-3.5" strokeWidth={1.75} aria-hidden="true" />Pull request</a>}
                    </div>
                    {changeable(r) && declared(r) && <div className="mt-0.5 text-[13px] text-secondary">platform.toml: {declared(r)}</div>}
                  </div>
                  {canManage && <Button variant="ghost" size="sm" disabled={checking} aria-label={`Check ${r.name} again`} onClick={() => onCheck([r.app_id])}>Check</Button>}
                </li>
              );
            })}
          </ul>
          <PageFooter paging={installedPage} noun={["app", "apps"]} pageKey="installed" shown={installedPage.items.length} />
        </details>
      )}
    </div>
  );
}

export function SettingsStep({ projectId, apps, settings, types, ai, aiReason = null, rationale, onChange, onSuggest }: { projectId: string; apps: AdoptionRow[]; settings: Record<string, Setting>; types: { id: string; label: string }[]; ai: boolean; aiReason?: string | null; rationale: Record<string, Rationale>; onChange: (id: string, patch: Partial<Setting>) => void; onSuggest: (id: string, proposal: Proposal) => void }) {
  const page = usePaged(apps, "settings");

  return (
    <div className="space-y-3">
      <Panel>
        <PanelHeader title="Settings per app" description={ai ? "Values start from what the last check detected in each repository. Suggest with AI reads its existing CI and build files and proposes them, with the reason for each; change only what is wrong." : "Values start from what the last check detected in each repository. Change only what is wrong."} />
        {!ai && aiReason && <div className="border-b border-border px-4 py-3"><AiUnavailable reason={aiReason} /></div>}
        <ul className="divide-y divide-border">
          {page.items.map((r) => {
            const s = settings[r.app_id];
            const why = rationale[r.app_id] ?? {};
            const installed = changeable(r);
            const typeOptions = [...(installed && !r.type ? [{ value: "", label: KEEP }] : []), ...types.map((t) => ({ value: t.id, label: t.label }))];
            return (
              <li key={r.app_id} className="space-y-2 px-4 py-3">
                <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_repeat(3,minmax(0,11rem))] md:items-start">
                  <span className="min-w-0 text-sm font-medium md:pt-2">
                    <span className="block truncate">{r.name}</span>
                    {installed && <small className="block text-xs font-normal text-secondary">Already installed: a change opens a pull request that updates its platform.toml.</small>}
                  </span>
                  <div><Select value={s.type} onChange={(type) => onChange(r.app_id, { type })} aria-label={`Type for ${r.name}`} options={typeOptions} /><Why s={why.type} /></div>
                  <div className="space-y-1">
                    <Select value={s.language} onChange={(language) => onChange(r.app_id, { language })} aria-label={`Language for ${r.name}`} options={keepable(LANGUAGES, installed)} className={fixable(r) && !s.language ? "ring-1 ring-status-warn" : undefined} />
                    {fixable(r) && !s.language && <p role="note" className="text-xs text-status-warn">The check could not detect the language. Pick one, or none.</p>}
                    <Why s={why.language} />
                  </div>
                  <div><Select value={s.ci} onChange={(ci) => onChange(r.app_id, { ci })} aria-label={`CI for ${r.name}`} options={keepable(CI, installed)} /><Why s={why.ci} /></div>
                </div>
                <AiSuggestion projectId={projectId} appId={r.app_id} task="adoption" available={ai} onResult={(res) => onSuggest(r.app_id, proposalOf(res.value))}>
                  {(res) => <ProposalView proposal={proposalOf(res.value)} />}
                </AiSuggestion>
              </li>
            );
          })}
        </ul>
        {apps.length > 0 && <PageFooter paging={page} noun={["app", "apps"]} pageKey="settings" shown={page.items.length} />}
      </Panel>
    </div>
  );
}

export function Running({ children }: { children: string }) {
  return <p role="status" className="flex items-center gap-2 text-sm text-secondary"><RefreshCw className="size-4 animate-spin" strokeWidth={1.75} aria-hidden="true" />{children}</p>;
}

export function ReviewStep({ projectId, jobId, run }: { projectId: string; jobId: string; run: InstallRun }) {
  const page = usePaged(run.apps, "plans", CARD_PER);

  return (
    <div className="space-y-3">
      <div className="grid gap-3 lg:grid-cols-2">
        {page.items.map((a) => <PlanCard key={a.app_id} projectId={projectId} jobId={jobId} result={a} />)}
      </div>
      {run.apps.length > 0 && <div className="overflow-hidden rounded-lg border border-border"><PageFooter paging={page} noun={["plan", "plans"]} pageKey="plans" sizes={CARD_PER_PAGE} shown={page.items.length} /></div>}
    </div>
  );
}

function PlanCard({ projectId, jobId, result }: { projectId: string; jobId: string; result: InstallResult }) {
  const state = stateLabel(result);
  const plan = result.plan;
  return (
    <Panel>
      <header className="flex flex-wrap items-center gap-2 border-b border-border px-4 py-3 text-sm font-medium">
        <span className="min-w-0 truncate">{result.name}</span>
        {plan ? <Badge>{plan.type}</Badge> : <Badge tone={state.tone} className="max-w-full truncate" title={state.label}>{result.reason && result.state === "failed" ? "failed" : state.label}</Badge>}
        {result.skipped && <Badge>skipped</Badge>}
        {plan && result.state === "update" && <Badge tone={state.tone}>{state.label}</Badge>}
        {plan && <span className="ml-auto"><AdoptionPromptButton projectId={projectId} appId={result.app_id} appName={result.name} job={jobId} /></span>}
      </header>
      {plan ? (
        <PanelBody className="space-y-3 text-sm">
          {plan.changes && plan.changes.length > 0 && (
            <ul aria-label={`Settings that change for ${result.name}`} className="space-y-0.5 rounded-md border border-status-warn/30 bg-status-warn/10 px-3 py-2 text-[13px]">
              {plan.changes.map((c) => <li key={c.field}><span className="text-secondary">{c.field}</span> <span className="font-mono">{c.from || "none"} → {c.to || "none"}</span></li>)}
            </ul>
          )}
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-[13px]">
            <dt className="text-secondary">Language</dt><dd className="font-mono">{plan.language || "none"}</dd>
            <dt className="text-secondary">CI</dt><dd className="font-mono">{plan.ci}{plan.detected_ci.length > 0 && <span className="font-sans text-secondary"> · detected {plan.detected_ci.join(", ")}</span>}</dd>
            <dt className="text-secondary">Version</dt><dd><span className="font-mono">{plan.version || "0.0.0"}</span>{plan.version_source && <span className="text-secondary"> · from {plan.version_source}</span>}</dd>
            <dt className="text-secondary">Branch</dt><dd className="font-mono">{plan.branch} → {plan.base}</dd>
          </dl>
          <ul aria-label={`Files for ${result.name}`} className="space-y-0.5 rounded-md border border-border bg-background px-3 py-2 font-mono text-xs">
            {plan.created.map((f) => <li key={`c-${f}`} className="text-status-ok"><span aria-label="created">+</span> {f}</li>)}
            {plan.kept.map((f) => <li key={`k-${f}`} className="text-secondary"><span aria-label="kept">=</span> {f}</li>)}
          </ul>
          {plan.warnings.map((w) => <div key={w} role="note" className="rounded-md border border-status-warn/30 bg-status-warn/10 px-3 py-2 text-[13px] text-status-warn">{w}</div>)}
        </PanelBody>
      ) : (
        result.reason && <PanelBody className="text-[13px] text-secondary">{result.reason}</PanelBody>
      )}
    </Panel>
  );
}

export function OpenStep({ plans }: { plans: InstallResult[] }) {
  const page = usePaged(plans, "open");

  return (
    <Panel>
      <PanelBody className="space-y-3">
        <h2 className="text-sm font-semibold">Ready to open {plural(plans.length, "pull request")}</h2>
        <p className="text-sm text-secondary">Each repository gets one commit on <span className="font-mono text-foreground">chore/platform</span> with the files from its plan and a pull request against its base branch. An app already on the platform gets its changed settings written into the [project] table of its platform.toml in that commit. The pull requests follow each repository&apos;s own protection rules; nothing merges by itself.</p>
        <ul className="space-y-1 text-sm">
          {page.items.map((a) => <li key={a.app_id}><span className="font-medium">{a.name}</span> <span className="font-mono text-[13px] text-secondary">→ {a.plan?.base}</span>{a.plan?.changes && a.plan.changes.length > 0 && <span className="text-[13px] text-secondary"> · updates {a.plan.changes.map((c) => c.field).join(", ")}</span>}</li>)}
        </ul>
      </PanelBody>
      {plans.length > 0 && <PageFooter paging={page} noun={["plan", "plans"]} pageKey="open" shown={page.items.length} />}
    </Panel>
  );
}

export function Results({ run }: { run: InstallRun }) {
  const page = usePaged(run.apps, "results");

  return (
    <Panel>
      <PanelHeader title="Results" description={`${run.opened} opened · ${run.skipped} skipped · ${run.failed} failed`} />
      <ul className="divide-y divide-border">
        {page.items.map((a) => {
          const state = stateLabel(a);
          return (
            <li key={a.app_id} className="flex flex-wrap items-center gap-2 px-4 py-3 text-sm font-medium">
              {a.name}
              <Badge tone={state.tone} className="max-w-full truncate" title={state.label}>{state.label}</Badge>
              {a.skipped && <Badge>skipped</Badge>}
              {a.pull_request?.url && <a href={a.pull_request.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-secondary underline underline-offset-4 hover:text-foreground">Open pull request <ExternalLink className="size-3" strokeWidth={1.75} /></a>}
            </li>
          );
        })}
      </ul>
      {run.apps.length > 0 && <PageFooter paging={page} noun={["app", "apps"]} pageKey="results" shown={page.items.length} />}
    </Panel>
  );
}
