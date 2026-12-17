"use client";

import { ArrowUpCircle, ChevronRight, Info, Lock, Minus, Plus, Trash2, TriangleAlert, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useMemo, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { StickyActions } from "@/components/ui/sticky-actions";
import { relativeTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { ApprovalPolicies, ApprovalPolicyAction, ApprovalPreviewTeam, ApprovalProjectPreview } from "@/lib/v1";
import { dropOverride, savePolicies } from "./actions";
import { type Draft, type Floor, type ResolutionGroup, type RuleDraft, LOCKED_HINT, MAX_REQUIRED, ROLE_LABELS, addApprover, approverOptions, changeOf, clampRequired, draftOf, expiryText, floorOf, followers, groupResolutions, ineffectiveText, isDirty, locks, resolutions, sourceText } from "./model";

type Person = { user_id: string; name: string };
type Project = { id: string; name: string };
type Props = { policy: ApprovalPolicies; preview: ApprovalProjectPreview[]; projects: Project[]; people: Person[]; project: string | null };

export function PolicyEditor({ policy, preview, projects, people, project }: Props) {
  const router = useRouter();
  const [saved, setSaved] = useState<Draft>(() => draftOf(policy));
  const [draft, setDraft] = useState<Draft>(() => draftOf(policy));
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmDrop, setConfirmDrop] = useState(false);
  const [pending, start] = useTransition();

  useEffect(() => {
    setSaved(draftOf(policy));
    setDraft(draftOf(policy));
  }, [policy]);

  const readOnly = !policy.can_edit;
  const dirty = isDirty(draft, saved);
  const projectName = projects.find((p) => p.id === project)?.name ?? preview.find((p) => p.project_id === project)?.project_name ?? null;
  const items = useMemo(() => followers(preview, project), [preview, project]);
  const own = project ? [] : preview.filter((p) => p.source === "project");
  const escalation = preview[0]?.escalation ?? [];
  const team = project ? items[0]?.team ?? null : null;
  const candidates = useMemo(() => {
    if (!project) return people;
    return (team?.members ?? []).filter((m) => m.role !== "viewer").map((m) => ({ user_id: m.user_id, name: m.name }));
  }, [project, people, team]);
  const orgRules = project ? policy.organization?.rules ?? null : null;
  const ineffective = project ? ineffectiveText(policy.ineffective ?? []) : null;
  const names = useMemo(() => new Map([...people, ...preview.flatMap((p) => p.team?.members ?? [])].map((p) => [p.user_id, p.name])), [people, preview]);

  const change = (action: string, rule: RuleDraft) => {
    setStatus(null);
    setDraft((d) => ({ ...d, actions: { ...d.actions, [action]: rule } }));
  };
  const setRule = (key: keyof Draft["rules"]) => {
    setStatus(null);
    setDraft((d) => ({ ...d, rules: { ...d.rules, [key]: !d.rules[key] } }));
  };

  const save = () => {
    setError(null);
    start(async () => {
      const r = await savePolicies(project, changeOf(draft, saved));
      if (!r.ok) { setError(r.error); return; }
      setSaved(draftOf(r.data));
      setDraft(draftOf(r.data));
      setStatus("Saved. New requests follow this policy; open ones keep the policy they opened with.");
      router.refresh();
    });
  };

  const discard = () => {
    setError(null);
    setStatus(null);
    setDraft(saved);
  };

  const drop = () => {
    if (!project) return;
    setError(null);
    start(async () => {
      const r = await dropOverride(project);
      setConfirmDrop(false);
      if (!r.ok) { setError(r.error); return; }
      setStatus(`${projectName ?? "The project"} follows the organization's policy again.`);
      router.refresh();
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="min-w-0 space-y-1 text-sm">
          <p className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
            <span className="text-secondary">{sourceText(policy, projectName)}</span>
            {policy.updated_at && <span className="text-xs text-muted-foreground" suppressHydrationWarning>Last saved {relativeTime(policy.updated_at)}{policy.updated_by ? ` by ${policy.updated_by}` : ""}.</span>}
          </p>
          {readOnly && <p className="flex items-center gap-1.5 text-xs text-secondary"><Info aria-hidden className="size-3.5" strokeWidth={1.75} />Read only: {project ? "changing a project's policy takes managing that project." : "changing the organization's policy takes an owner or admin."}</p>}
        </div>
        <div className="flex w-full shrink-0 flex-col gap-1 md:w-auto md:items-end">
          <div className="flex w-full items-center gap-2 md:w-auto">
            <span className="shrink-0 text-xs text-secondary">Applies to</span>
            <div className="min-w-0 flex-1 md:w-64 md:flex-none">
              <Select
                aria-label="Applies to"
                value={project ?? ""}
                disabled={dirty || pending}
                onChange={(v) => router.push(v ? `/policies?project=${encodeURIComponent(v)}` : "/policies")}
                options={[{ value: "", label: "Organization", hint: "Every project without its own" }, ...projects.map((p) => ({ value: p.id, label: p.name, hint: "Project override" }))]}
              />
            </div>
          </div>
          {dirty && <span className="text-xs text-muted-foreground">Save or discard first to switch.</span>}
        </div>
      </div>

      {project && policy.overridden && !readOnly && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border px-4 py-3 text-sm">
          {confirmDrop ? (
            <>
              <span className="min-w-0 flex-1">Delete this project&apos;s own policy? {projectName ?? "It"} follows the organization&apos;s policy for new requests.</span>
              <Button variant="danger" size="sm" onClick={drop} loading={pending} disabled={dirty}>Delete override</Button>
              <Button variant="outline" size="sm" onClick={() => setConfirmDrop(false)} disabled={pending}>Keep it</Button>
            </>
          ) : (
            <>
              <span className="min-w-0 flex-1 text-secondary">This project has its own policy.</span>
              <Button variant="outline" size="sm" onClick={() => setConfirmDrop(true)} disabled={pending || dirty}><Trash2 aria-hidden className="size-3.5" strokeWidth={1.75} /> Delete override</Button>
            </>
          )}
        </div>
      )}

      {ineffective && (
        <p className="flex items-start gap-2 rounded-lg border border-border px-4 py-3 text-sm text-secondary">
          <Lock aria-hidden className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} />
          <span>{ineffective}</span>
        </p>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-3">
        <Panel aria-labelledby="policy-actions" className="lg:col-span-2">
          <PanelHeader title={<span id="policy-actions">Actions</span>} description="Whether each action waits for an approval, which roles of the project's team approve, and how many approvals it needs." />
          <ul className="divide-y divide-border-subtle">
            {policy.actions.map((a) => {
              const floor = project ? floorOf(policy, a.action) : null;
              return (
                <ActionRow
                  key={a.action}
                  action={a}
                  rule={draft.actions[a.action]}
                  readOnly={readOnly || pending}
                  people={candidates}
                  names={names}
                  floor={floor}
                  team={team}
                  groups={groupResolutions(resolutions(items, a.action, draft, saved, floor))}
                  onChange={(rule) => change(a.action, rule)}
                />
              );
            })}
          </ul>
          {own.length > 0 && <p className="border-t border-border-subtle px-4 py-3 text-xs text-secondary">Keep their own policy, so this one does not apply to them: {own.map((p) => p.project_name).join(", ")}.</p>}
        </Panel>

        <Panel aria-labelledby="policy-rules">
          <PanelHeader title={<span id="policy-rules">Rules</span>} />
          <ul className="divide-y divide-border-subtle">
            <RuleRow label="E-mail the approvers when a request opens" hint="They get a reminder before it expires; the requester gets an e-mail with the decision." on={draft.rules.email_approvers} locked={!!orgRules?.email_approvers} disabled={readOnly || pending} onToggle={() => setRule("email_approvers")} />
            <RuleRow label="The requester cannot approve their own request" hint="Unless they are the only person who can approve it. An agent session counts as the person who owns it." on={draft.rules.no_self_approval} locked={!!orgRules?.no_self_approval} disabled={readOnly || pending} onToggle={() => setRule("no_self_approval")} />
            <li className="flex items-start gap-3 px-4 py-3">
              <span className="flex w-10 shrink-0 justify-center"><ArrowUpCircle aria-hidden className="mt-0.5 size-5 text-secondary" strokeWidth={1.75} /></span>
              <span className="min-w-0 space-y-0.5">
                <span className="block text-sm font-medium">Escalation</span>
                <span className="block text-xs leading-5 text-secondary">
                  A project with no team sends its approvals to the organization&apos;s owners and admins{escalation.length ? ` (${escalation.map((p) => p.name).join(", ")})` : ""}. Otherwise only the project&apos;s team approves: owners and admins outside it do not, and a role nobody holds adds nobody.
                </span>
              </span>
            </li>
          </ul>
        </Panel>
      </div>

      {!readOnly && (
        <StickyActions className="mx-0 flex flex-col gap-3 rounded-lg border sm:flex-row sm:items-center">
          <Button size="lg" onClick={save} disabled={!dirty} loading={pending && dirty}>Save</Button>
          <Button size="lg" variant="outline" onClick={discard} disabled={!dirty || pending}>Discard</Button>
          <span role="status" className="text-[13px] text-secondary">{dirty ? "Unsaved changes" : status}</span>
        </StickyActions>
      )}
      {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
    </div>
  );
}

function RuleRow({ label, hint, on, locked, disabled, onToggle }: { label: string; hint: string; on: boolean; locked: boolean; disabled: boolean; onToggle: () => void }) {
  return (
    <li className="flex items-start gap-3 px-4 py-3">
      <Switch on={on} label={label} disabled={disabled || (locked && on)} onClick={onToggle} />
      <span className="min-w-0 space-y-0.5">
        <span className="block text-sm font-medium">{label}</span>
        <span className="block text-xs leading-5 text-secondary">{hint}</span>
        {locked && on && <Locked text={`${LOCKED_HINT}: it stays on here.`} />}
      </span>
    </li>
  );
}

function Locked({ text }: { text: string }) {
  return <span className="flex items-center gap-1.5 text-xs text-muted-foreground"><Lock aria-hidden className="size-3.5 shrink-0" strokeWidth={1.75} />{text}</span>;
}

type RowProps = { action: ApprovalPolicyAction; rule: RuleDraft; readOnly: boolean; people: Person[]; names: Map<string, string>; floor: Floor | null; team: ApprovalPreviewTeam | null; groups: ResolutionGroup[]; onChange: (rule: RuleDraft) => void };

function floorText(floor: Floor): string {
  const roles = floor.roles.map((r) => ROLE_LABELS[r].toLowerCase());
  const who = [...roles, ...(floor.member_ids.length ? [`${floor.member_ids.length} named member${floor.member_ids.length === 1 ? "" : "s"}`] : [])];
  return `${LOCKED_HINT}: it stays on, with at least ${floor.required} approval${floor.required === 1 ? "" : "s"}${who.length ? `, approvers among ${who.join(", ")}` : ""}.`;
}

function ActionRow({ action, rule, readOnly, people, names, floor, team, groups, onChange }: RowProps) {
  const options = approverOptions(rule, people, floor, team);
  const lock = locks(floor);

  return (
    <li className="flex items-start gap-3 px-4 py-3">
      <Switch on={rule.enabled} label={`Require approval: ${action.label}`} disabled={readOnly || (lock.enabled && rule.enabled)} onClick={() => onChange({ ...rule, enabled: !rule.enabled })} />
      <div className="min-w-0 flex-1 space-y-2.5">
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
          <span className="min-w-0 flex-[1_1_220px] space-y-0.5">
            <span className="block text-sm font-medium">{action.label}</span>
            <span className="block text-xs text-secondary">{action.hint}</span>
          </span>
          {rule.enabled && (
            <span className="flex items-center gap-2">
              <span className="text-[13px] text-secondary" id={`${action.action}-required`}>Approvals needed</span>
              <span role="group" aria-labelledby={`${action.action}-required`} className="inline-flex items-center rounded-md border border-border">
                <button type="button" aria-label="Fewer approvals" disabled={readOnly || rule.required <= lock.minRequired} onClick={() => onChange({ ...rule, required: Math.max(lock.minRequired, clampRequired(rule.required - 1)) })} className="flex size-8 items-center justify-center text-secondary hover:text-foreground disabled:opacity-40"><Minus aria-hidden className="size-3.5" strokeWidth={2} /></button>
                <span className="min-w-6 text-center text-sm font-semibold" aria-live="polite">{rule.required}</span>
                <button type="button" aria-label="More approvals" disabled={readOnly || rule.required >= MAX_REQUIRED} onClick={() => onChange({ ...rule, required: clampRequired(rule.required + 1) })} className="flex size-8 items-center justify-center text-secondary hover:text-foreground disabled:opacity-40"><Plus aria-hidden className="size-3.5" strokeWidth={2} /></button>
              </span>
            </span>
          )}
        </div>

        {rule.enabled && (
          <>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-[13px] text-secondary">Approvers</span>
              {rule.roles.map((r) => (
                <Chip key={r} group="Role" label={ROLE_LABELS[r]} disabled={readOnly} onRemove={() => onChange({ ...rule, roles: rule.roles.filter((x) => x !== r) })} />
              ))}
              {rule.member_ids.map((id) => (
                <Chip key={id} group="Member" label={names.get(id) ?? "Former member"} disabled={readOnly} onRemove={() => onChange({ ...rule, member_ids: rule.member_ids.filter((x) => x !== id) })} />
              ))}
              {!readOnly && options.length > 0 && (
                <div className="w-44">
                  <Select aria-label={`Add approver to ${action.label}`} size="sm" value="" placeholder="Add approver" options={options} onChange={(v) => onChange(addApprover(rule, v))} icon={<Plus className="size-3.5" strokeWidth={2} />} />
                </div>
              )}
            </div>
            <p className="text-xs text-muted-foreground">{expiryText(rule, action)}</p>
            {floor && <Locked text={floorText(floor)} />}
            <Resolved groups={groups} />
          </>
        )}
      </div>
    </li>
  );
}

function Chip({ group, label, disabled, onRemove }: { group: string; label: string; disabled: boolean; onRemove: () => void }) {
  return (
    <span className="inline-flex min-h-8 items-center gap-1.5 rounded-full border border-border-hover bg-surface-hover py-0.5 pl-3 pr-1 text-[13px]">
      <span className="text-[11px] text-secondary">{group}</span>
      <span>{label}</span>
      <button type="button" aria-label={`Remove ${label}`} disabled={disabled} onClick={onRemove} className="flex size-6 items-center justify-center rounded-full text-secondary hover:bg-surface-selected hover:text-foreground disabled:pointer-events-none disabled:opacity-40"><X aria-hidden className="size-3" strokeWidth={2.5} /></button>
    </span>
  );
}

function Resolved({ groups }: { groups: ResolutionGroup[] }) {
  if (groups.length === 0) return <p className="text-xs text-secondary">No project you reach follows this policy, so it resolves to nobody yet.</p>;
  return (
    <ul className="divide-y divide-border-subtle rounded-md border border-border-subtle">
      {groups.map((g) => <Group key={g.projects[0].id} group={g} />)}
    </ul>
  );
}

function Group({ group }: { group: ResolutionGroup }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const { resolution, problems, sole, warn } = group;
  return (
    <li className="text-xs leading-5">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)} className={cn("flex w-full items-start gap-1.5 rounded-md px-2.5 py-1.5 text-left hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", warn ? "text-status-warn" : "text-secondary")}>
        <ChevronRight aria-hidden className={cn("mt-0.5 size-3.5 shrink-0 transition-transform", open && "rotate-90")} strokeWidth={2} />
        {warn && <TriangleAlert role="img" aria-label="Warning" className="mt-0.5 size-3.5 shrink-0" strokeWidth={2} />}
        <span className="min-w-0">{group.summary}</span>
      </button>
      <div id={id} hidden={!open} className="space-y-1 px-2.5 pb-2 pl-7">
        <p className="text-foreground">{group.projects.map((p) => p.name).join(", ")}</p>
        <p className={warn ? "text-status-warn" : "text-secondary"}>{resolution.text}</p>
        {problems.map((w, i) => <p key={`${w.code}-${i}`} className="text-status-warn">{w.message}</p>)}
        {sole && <p className="text-muted-foreground">{sole}</p>}
      </div>
    </li>
  );
}
