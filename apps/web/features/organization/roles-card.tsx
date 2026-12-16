"use client";

import { Check, ChevronRight, Info } from "lucide-react";
import { Fragment, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { TBody, Table, Td, Th, Tr } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import type { AccessCatalog, PermissionInfo, RoleInfo } from "@/lib/permissions";

type Group = { id: string; label: string; permissions: PermissionInfo[] };

const RISK_TONE: Record<string, "neutral" | "info" | "warning" | "danger"> = { low: "neutral", medium: "info", high: "warning", critical: "danger" };

export function groupPermissions(access: AccessCatalog): Group[] {
  const labels = new Map((access.domains ?? []).map((d) => [d.id, d.label]));
  const groups: Group[] = [];

  for (const p of access.permissions) {
    const id = p.domain ?? p.id.split(".")[0];
    let group = groups.find((g) => g.id === id);
    if (!group) {
      group = { id, label: labels.get(id) ?? id, permissions: [] };
      groups.push(group);
    }
    group.permissions.push(p);
  }

  return groups;
}

function holders(roles: RoleInfo[], permission: string): RoleInfo[] {
  return roles.filter((r) => r.permissions.includes(permission));
}

function RiskBadge({ risk }: { risk?: string }) {
  if (!risk) return null;
  return <Badge tone={RISK_TONE[risk] ?? "neutral"} className="capitalize">{risk} risk</Badge>;
}

function Details({ permission, domain, roles }: { permission: PermissionInfo; domain: string; roles: RoleInfo[] }) {
  const granted = holders(roles, permission.id);

  return (
    <dl className="grid gap-x-6 gap-y-2 text-[13px] sm:grid-cols-[8rem_1fr]">
      <dt className="text-secondary">Title</dt>
      <dd>{permission.title ?? permission.id}</dd>
      <dt className="text-secondary">Description</dt>
      <dd className="whitespace-normal">{permission.description}</dd>
      <dt className="text-secondary">Service</dt>
      <dd>{domain}</dd>
      <dt className="text-secondary">Risk</dt>
      <dd>{permission.risk ? <RiskBadge risk={permission.risk} /> : "—"}</dd>
      <dt className="text-secondary">Roles</dt>
      <dd className="flex flex-wrap gap-1.5">{granted.length ? granted.map((r) => <Badge key={r.id}>{r.label}</Badge>) : "None"}</dd>
    </dl>
  );
}

function Toggle({ permission, open, controls, onToggle }: { permission: PermissionInfo; open: boolean; controls: string; onToggle: () => void }) {
  return (
    <button type="button" aria-expanded={open} aria-controls={controls} onClick={onToggle} className="flex w-full min-w-0 items-start gap-2 rounded-sm text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-foreground">
      <ChevronRight aria-hidden className={cn("mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform", open && "rotate-90")} strokeWidth={2} />
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          <span className="font-mono text-[13px]">{permission.id}</span>
          {permission.title && <span className="text-[13px]">{permission.title}</span>}
        </span>
        <span className={cn("mt-0.5 block text-[13px] text-secondary", open ? "whitespace-normal" : "line-clamp-1")} title={permission.description}>{permission.description}</span>
      </span>
    </button>
  );
}

export function RolesCard({ access }: { access: AccessCatalog }) {
  const roles = [...access.roles, ...access.team_roles];
  const groups = groupPermissions(access);
  const [viewing, setViewing] = useState(roles[0]?.id ?? "");
  const [open, setOpen] = useState<Set<string>>(new Set());
  const role = roles.find((r) => r.id === viewing) ?? roles[0];

  function toggle(id: string) {
    setOpen((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <Panel>
      <PanelHeader title={<>Roles and permissions <Info className="size-3.5 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-label="Organization roles are set under Members, team roles under Teams" /></>} description="What each organization role and team role can do, grouped by service. Open a permission for its full description, risk and the roles that hold it." aside={<Badge className="h-6 shrink-0 px-2.5">{roles.length} roles</Badge>} />
      <div className="lg:hidden">
        <div className="border-b border-border-subtle px-4 py-3">
          <label className="block">
            <span className="mb-1 block text-xs text-secondary">Viewing role</span>
            <Select size="lg" aria-label="Viewing role" value={viewing} onChange={setViewing} options={roles.map((r) => ({ value: r.id, label: r.label }))} />
          </label>
          {role?.description && <p className="mt-2 text-[13px] text-secondary">{role.description}</p>}
        </div>
        {groups.map((g) => (
          <section key={g.id} aria-label={g.label}>
            <h3 className="border-b border-border-subtle bg-surface-hover px-4 py-2 text-xs font-medium uppercase tracking-wide text-secondary">{g.label}</h3>
            <ul className="divide-y divide-border-subtle">
              {g.permissions.map((p) => {
                const allowed = !!role?.permissions.includes(p.id);
                const expanded = open.has(p.id);
                const panel = `permission-m-${p.id}`;
                return (
                  <li key={p.id} className="px-4 py-3">
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1"><Toggle permission={p} open={expanded} controls={panel} onToggle={() => toggle(p.id)} /></div>
                      {allowed ? <Check aria-label="allowed" className="mt-0.5 size-4 shrink-0" strokeWidth={2.5} /> : <span aria-label="not allowed" className="mt-0.5 shrink-0 text-muted-foreground">—</span>}
                    </div>
                    {expanded && <div id={panel} className="mt-3 pl-6"><Details permission={p} domain={g.label} roles={roles} /></div>}
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
      <div className="hidden lg:block">
        <Table columns={[{ width: 100 - 9 * roles.length }, ...roles.map(() => ({ width: 9 }))]}>
          <thead>
            <tr>
              <Th>Permission</Th>
              {roles.map((r) => <Th key={r.id} align="center" title={r.description}>{r.label}</Th>)}
            </tr>
          </thead>
          <TBody>
            {groups.map((g) => (
              <Fragment key={g.id}>
                <Tr>
                  <Th scope="colgroup" colSpan={roles.length + 1} className="bg-surface-hover text-xs uppercase tracking-wide text-secondary">{g.label}</Th>
                </Tr>
                {g.permissions.map((p) => {
                  const expanded = open.has(p.id);
                  const panel = `permission-d-${p.id}`;
                  return (
                    <Fragment key={p.id}>
                      <Tr>
                        <Td><Toggle permission={p} open={expanded} controls={panel} onToggle={() => toggle(p.id)} /></Td>
                        {roles.map((r) => (
                          <Td key={r.id} align="center">
                            {r.permissions.includes(p.id) ? <Check aria-label={`${r.label}: allowed`} className="mx-auto size-4" strokeWidth={2.5} /> : <span aria-label={`${r.label}: not allowed`} className="text-muted-foreground">—</span>}
                          </Td>
                        ))}
                      </Tr>
                      {expanded && (
                        <Tr id={panel}>
                          <Td colSpan={roles.length + 1} className="bg-surface-hover pl-10"><Details permission={p} domain={g.label} roles={roles} /></Td>
                        </Tr>
                      )}
                    </Fragment>
                  );
                })}
              </Fragment>
            ))}
          </TBody>
        </Table>
      </div>
    </Panel>
  );
}
