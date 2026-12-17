"use client";

import { ArrowUpRight, FolderGit2, Pencil, Plus, Trash2, UserMinus, Users, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/input";
import { Cell, DataTable, Inline, type PageState } from "@/components/ui/data-table";
import { HeldNotice } from "@/components/ui/held-notice";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { StickyActions } from "@/components/ui/sticky-actions";
import type { HeldResult } from "@/lib/held";
import type { Held } from "@/lib/types";
import { usePaged } from "@/lib/use-paged";
import { addMemberToTeam, changeTeamRole, editTeam, removeMemberFromTeam, removeTeam, setProjectTeam } from "./teams-actions";

export type TeamInfo = { id: string; name: string; description: string; oncall: string; supportName: string; supportUrl: string };
import { EmailCell } from "./email-cell";
import { type RoleOption, TeamRoleSelect } from "./team-role-select";

type Member = { id: string; userId: string; name: string; email: string | null; role: string };
type Candidate = { userId: string; name: string; email: string | null };
type Project = { id: string; name: string; slug: string; description: string | null };
type CandidateProject = { id: string; name: string; teamName: string | null };

export function TeamDetail({ team, members, membersPaging, candidates, projects, candidatesProjects, roles, canManage, canManageMembers }: { team: TeamInfo; members: Member[]; membersPaging: PageState; candidates: Candidate[]; projects: Project[]; candidatesProjects: CandidateProject[]; roles: RoleOption[]; canManage: boolean; canManageMembers: boolean }) {
  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <MembersPanel team={team} members={members} paging={membersPaging} candidates={candidates} roles={roles} canManage={canManageMembers} />
      <ProjectsPanel team={team} projects={projects} candidates={candidatesProjects} canAssign={canManageMembers} canUnassign={canManage} />
      {canManage && <SettingsPanel team={team} />}
    </div>
  );
}

function MembersPanel({ team, members, paging, candidates, roles, canManage }: { team: { id: string }; members: Member[]; paging: PageState; candidates: Candidate[]; roles: RoleOption[]; canManage: boolean }) {
  const [adding, setAdding] = useState(false);
  const [leaving, setLeaving] = useState<Member | null>(null);
  const [role, setRole] = useState("developer");
  const [userId, setUserId] = useState(candidates[0]?.userId ?? "");
  const [error, setError] = useState<string | null>(null);
  const [held, setHeld] = useState<Held | null>(null);
  const [pending, start] = useTransition();
  const act = (call: () => Promise<HeldResult>, done?: () => void) => start(async () => {
    setError(null);
    setHeld(null);
    const r = await call();
    if (!r.ok) { setError(r.error); return; }
    if ("held" in r) setHeld(r.held);
    done?.();
  });

  return (
    <div className="space-y-3">
      {error && <div className="rounded-md border border-border px-3 py-2 text-[13px] text-secondary">{error}</div>}
      {held && <HeldNotice held={held} />}
      <DataTable
        title="Members"
        rows={members}
        paging={paging}
        pageKey="members"
        rowKey={(m) => m.id}
        noun={["member", "members"]}
        action={canManage ? <Button size="sm" variant="outline" disabled={candidates.length === 0} onClick={() => { setUserId(candidates[0]?.userId ?? ""); setRole("developer"); setAdding(true); }}><Plus className="size-3.5" strokeWidth={2} /> Add member</Button> : undefined}
        empty={{ icon: Users, title: "Nobody here yet", text: "Members must belong to the organization first." }}
        columns={[
          { key: "name", label: "Member", width: 30, render: (m) => <Inline><span className="flex size-7 shrink-0 items-center justify-center rounded-full border border-border text-[11px] font-semibold uppercase">{m.name.slice(0, 2)}</span><Cell className="font-medium">{m.name}</Cell></Inline> },
          ...(members.some((m) => m.email) ? [{ key: "email", label: "Email", width: 30, hideBelow: "md" as const, render: (m: Member) => <EmailCell email={m.email} /> }] : []),
          { key: "role", label: "Team role", width: 25, render: (m) => <TeamRoleSelect subject={m.name} value={m.role} roles={roles} disabled={!canManage || pending} onChange={(v) => act(() => changeTeamRole(team.id, m.id, v))} /> },
          { key: "actions", label: "Actions", width: 15, actions: true, render: (m) => canManage ? <button type="button" title="Remove from team" aria-label={`Remove ${m.name} from team`} disabled={pending} onClick={() => setLeaving(m)} className={buttonVariants({ variant: "ghost", size: "icon" })}><UserMinus className="size-4" strokeWidth={1.75} /></button> : null },
        ]}
      />
      <Dialog
        open={adding}
        onClose={() => !pending && setAdding(false)}
        title="Add member"
        description="Only organization members can join a team. Invite people under Team → Members."
        footer={<><Button variant="ghost" onClick={() => setAdding(false)} disabled={pending}>Cancel</Button><Button disabled={pending || !userId} onClick={() => act(() => addMemberToTeam(team.id, userId, role), () => setAdding(false))}>{pending ? "Adding…" : "Add"}</Button></>}
      >
        <label className="block text-sm"><span className="mb-1 block text-xs text-secondary">Member</span>
          <Select autoFocus value={userId} onChange={setUserId} options={candidates.map((c) => ({ value: c.userId, label: c.name, hint: c.email ?? undefined }))} />
        </label>
        <label className="mt-3 block text-sm"><span className="mb-1 block text-xs text-secondary">Team role</span>
          <Select value={role} onChange={setRole} aria-label="Team role" options={roles.map((r) => ({ value: r.id, label: r.label, hint: r.description }))} />
        </label>
      </Dialog>
      <ConfirmDialog
        open={leaving !== null}
        onClose={() => setLeaving(null)}
        title={leaving ? `Remove ${leaving.name} from the team?` : ""}
        description="They lose the team's access to its projects. They stay in the organization."
        confirmLabel="Remove from team"
        danger
        pending={pending}
        onConfirm={() => { const m = leaving; setLeaving(null); if (m) act(() => removeMemberFromTeam(team.id, m.id)); }}
      />
    </div>
  );
}

function ProjectsPanel({ team, projects, candidates, canAssign, canUnassign }: { team: { id: string }; projects: Project[]; candidates: CandidateProject[]; canAssign: boolean; canUnassign: boolean }) {
  const page = usePaged(projects, "projects");
  const [adding, setAdding] = useState(false);
  const [projectId, setProjectId] = useState(candidates[0]?.id ?? "");
  const [error, setError] = useState<string | null>(null);
  const [held, setHeld] = useState<Held | null>(null);
  const [pending, start] = useTransition();
  const chosen = candidates.find((c) => c.id === projectId);
  const assign = (id: string, on: boolean, done?: () => void) => start(async () => {
    setError(null);
    setHeld(null);
    const r = await setProjectTeam(team.id, id, on);
    if (!r.ok) { setError(r.error); return; }
    if ("held" in r) setHeld(r.held);
    done?.();
  });

  return (
    <div className="space-y-3">
      {error && <div className="rounded-md border border-border px-3 py-2 text-[13px] text-secondary">{error}</div>}
      {held && <HeldNotice held={held} />}
      <DataTable
        title="Projects"
        rows={page.items}
        paging={page}
        pageKey="projects"
        rowKey={(p) => p.id}
        noun={["project", "projects"]}
        action={canAssign ? <Button size="sm" variant="outline" disabled={candidates.length === 0} onClick={() => { setProjectId(candidates[0]?.id ?? ""); setAdding(true); }}><Plus className="size-3.5" strokeWidth={2} /> Assign project</Button> : undefined}
        empty={{ icon: FolderGit2, title: "No projects assigned", text: "A project belongs to one team at a time. Its members see it and act on it with their team role." }}
        columns={[
          { key: "name", label: "Project", width: 45, render: (p) => <Inline><FolderGit2 className="size-4 shrink-0 text-secondary" strokeWidth={1.75} /><Link href={`/projects/${p.id}`} className="truncate font-medium hover:underline underline-offset-4" title={p.name}>{p.name}</Link></Inline> },
          { key: "slug", label: "Slug", width: 40, hideBelow: "md", render: (p) => <Cell mono muted>{p.slug}</Cell> },
          { key: "actions", label: "Actions", width: 15, actions: true, render: (p) => <span className="inline-flex items-center gap-1"><Link href={`/projects/${p.id}`} title="Open project" aria-label={`Open ${p.name}`} className={buttonVariants({ variant: "ghost", size: "icon" })}><ArrowUpRight className="size-4" strokeWidth={1.75} /></Link>{canUnassign && <button type="button" title="Unassign" aria-label={`Unassign ${p.name}`} disabled={pending} onClick={() => assign(p.id, false)} className={buttonVariants({ variant: "ghost", size: "icon" })}><X className="size-4" strokeWidth={1.75} /></button>}</span> },
        ]}
      />
      <Dialog
        open={adding}
        onClose={() => !pending && setAdding(false)}
        title="Assign project"
        description="Moves the project under this team."
        footer={<><Button variant="ghost" onClick={() => setAdding(false)} disabled={pending}>Cancel</Button><Button disabled={pending || !projectId} onClick={() => assign(projectId, true, () => setAdding(false))}>{pending ? "Assigning…" : "Assign"}</Button></>}
      >
        <div className="space-y-2">
          <label className="block text-sm"><span className="mb-1 block text-xs text-secondary">Project</span>
            <Select autoFocus value={projectId} onChange={setProjectId} options={candidates.map((c) => ({ value: c.id, label: c.name, hint: c.teamName ?? undefined }))} />
          </label>
          {chosen?.teamName && <p className="text-xs text-muted-foreground">Currently under {chosen.teamName}; it moves here.</p>}
        </div>
      </Dialog>
    </div>
  );
}

function SettingsPanel({ team }: { team: TeamInfo }) {
  const router = useRouter();
  const [name, setName] = useState(team.name);
  const [description, setDescription] = useState(team.description);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const [oncall, setOncall] = useState(team.oncall);
  const [supportName, setSupportName] = useState(team.supportName);
  const [supportUrl, setSupportUrl] = useState(team.supportUrl);
  const dirty = name !== team.name || description !== team.description || oncall !== team.oncall || supportName !== team.supportName || supportUrl !== team.supportUrl;

  return (
    <Panel className="lg:col-span-2">
      <PanelHeader title="Team settings" aside={<Badge><Users className="size-3" strokeWidth={2} /> {team.name}</Badge>} />
      <PanelBody className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Description"><Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional" /></Field>
          <Field label="On call"><Input value={oncall} onChange={(e) => setOncall(e.target.value)} placeholder="Person, rotation or paging link" maxLength={200} /></Field>
          <Field label="Support channel"><Input value={supportName} onChange={(e) => setSupportName(e.target.value)} placeholder="#payments-help" maxLength={100} /></Field>
          <Field label="Support channel URL"><Input value={supportUrl} onChange={(e) => setSupportUrl(e.target.value)} placeholder="https://…" inputMode="url" /></Field>
        </div>
        <StickyActions className="flex flex-wrap items-center gap-2">
          <Button size="sm" disabled={pending || !dirty || !name.trim()} onClick={() => start(async () => { setError(null); const r = await editTeam(team.id, name, description, { oncall, supportName, supportUrl }); if (!r.ok) setError(r.error); })}><Pencil className="size-3.5" strokeWidth={1.75} /> {pending ? "Saving…" : "Save"}</Button>
          <Button size="sm" variant="outline" disabled={pending} onClick={() => setConfirm(true)}><Trash2 className="size-3.5" strokeWidth={1.75} /> Delete team</Button>
        </StickyActions>
        {error && <div className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </PanelBody>
      <ConfirmDialog
        open={confirm}
        onClose={() => setConfirm(false)}
        title={`Delete ${team.name}?`}
        description="Its projects stay in the organization without a team. Members keep their organization access."
        confirmLabel="Delete team"
        danger
        pending={pending}
        onConfirm={() => start(async () => { const r = await removeTeam(team.id); if (r.ok) router.push("/organization/teams"); else { setConfirm(false); setError(r.error); } })}
      />
    </Panel>
  );
}
