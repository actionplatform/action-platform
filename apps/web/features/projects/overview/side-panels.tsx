import { Activity, BookOpen, Boxes, CalendarOff, FileText, LifeBuoy, Link2, PhoneCall, ScrollText, ShieldCheck, UserCheck, Users, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Panel, PanelHeader } from "@/components/ui/panel";
import type { Protection } from "@/lib/protection";
import type { FreezeRow } from "@/lib/v1";
import { freezeWhen } from "@/features/freezes";
import { summaryOf } from "@/features/protection";
import type { Dependency, OperationalLink } from "../model";
import { type DeployApproval, freezeOnNow } from "./model";

const linkClass = "text-[13px] text-foreground underline-offset-4 hover:underline";

function Item({ icon: Icon, label, aside, children }: { icon: LucideIcon; label: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-start gap-3 px-4 py-3 text-sm">
      <Icon className="mt-0.5 size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden />
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs text-muted-foreground">{label}</span>
          {aside}
        </div>
        <div className="mt-1 min-w-0">{children}</div>
      </div>
    </div>
  );
}

export type ReadinessData = { protection: Protection | null; approvals: DeployApproval[] | null; freezes: { items: FreezeRow[]; timezone: string; now?: string } | null };

export function ReadinessPanel({ data, settingsHref, policiesHref, calendarHref, requestHref = null }: { data: ReadinessData; settingsHref: string; policiesHref: string; calendarHref: string; requestHref?: string | null }) {
  const protection = summaryOf(data.protection);
  const now = data.freezes?.now;
  const frozen = now ? (data.freezes?.items ?? []).filter((f) => freezeOnNow(f, now)) : [];
  return (
    <Panel>
      <PanelHeader title="Readiness" />
      <div className="divide-y divide-border-subtle">
        <Item icon={ShieldCheck} label="Branch protection" aside={<Link href={settingsHref} className={linkClass}>Settings</Link>}>
          <Badge tone={protection.tone}>{protection.label}</Badge>
          <p className="mt-1 text-[13px] break-words text-secondary">{protection.detail}</p>
        </Item>
        {data.approvals && (
          <Item icon={UserCheck} label="Deploy approval" aside={<Link href={policiesHref} className={linkClass}>Policies</Link>}>
            {data.approvals.length === 0 ? (
              <span className="text-secondary">Not required</span>
            ) : (
              <ul className="space-y-0.5">
                {data.approvals.map((a) => <li key={a.label} className="break-words">{a.label} <span className="text-secondary">· {a.required} {a.required === 1 ? "approval" : "approvals"}</span></li>)}
              </ul>
            )}
          </Item>
        )}
        {data.freezes && (
          <Item icon={CalendarOff} label="Freeze windows" aside={<Link href={calendarHref} className={linkClass}>Calendar</Link>}>
            {data.freezes.items.length === 0 ? (
              <span className="text-secondary">None reach this app</span>
            ) : (
              <ul className="space-y-1.5">
                {data.freezes.items.map((f) => (
                  <li key={f.id} className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 break-words">{f.name}{frozen.includes(f) && <Badge tone="warning">On now</Badge>}</div>
                    <div className="font-mono text-xs text-secondary">{freezeWhen(f)} <span className="text-muted-foreground">{data.freezes?.timezone}</span></div>
                    <div className="text-xs text-muted-foreground">{f.criticalities.join(", ")} scopes</div>
                  </li>
                ))}
              </ul>
            )}
            {frozen.length > 0 && (
              <div className="mt-2 space-y-1.5">
                <p className="text-[13px] text-secondary">Deploys to {[...new Set(frozen.flatMap((f) => f.criticalities))].join(", ")} scopes are held now. Only a hotfix release passes: deploying it with a reason opens an approval request.</p>
                {requestHref && <Link href={requestHref} className={buttonVariants({ variant: "outline", size: "sm" })}><UserCheck className="size-3.5" strokeWidth={1.75} aria-hidden /> Request approval</Link>}
              </div>
            )}
          </Item>
        )}
      </div>
    </Panel>
  );
}

export type OwnerTeam = { id: string; name: string; oncall?: string | null; supportName?: string | null; supportUrl?: string | null };

function hostOf(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

function isWebUrl(text: string): boolean {
  return /^https?:\/\/\S+$/i.test(text);
}

function ContactRow({ icon, label, editHref, children }: { icon: LucideIcon; label: string; editHref: string | null; children: ReactNode }) {
  if (children) return <Item icon={icon} label={label}>{children}</Item>;
  if (!editHref) return null;

  return (
    <Item icon={icon} label={label} aside={<Link href={editHref} className={linkClass}>Edit</Link>}>
      <span className="text-secondary">Not set</span>
    </Item>
  );
}

export function OwnershipPanel({ team, settingsHref, canAssign, canEditTeam = false }: { team: OwnerTeam | null; settingsHref: string; canAssign: boolean; canEditTeam?: boolean }) {
  const teamHref = team ? `/organization/teams/${team.id}` : null;
  const oncall = team?.oncall?.trim() ?? "";
  const supportUrl = team?.supportUrl?.trim() ?? "";
  const supportLabel = team?.supportName?.trim() || (supportUrl ? hostOf(supportUrl) : "");

  return (
    <Panel>
      <PanelHeader title="Ownership" />
      <div className="divide-y divide-border-subtle">
        <Item icon={Users} label="Team">
          {team ? (
            <Link href={`/organization/teams/${team.id}`} className="break-words underline-offset-4 hover:underline">{team.name}</Link>
          ) : (
            <p className="text-secondary">No team owns this project.{canAssign && <> <Link href={settingsHref} className={linkClass}>Assign a team</Link></>}</p>
          )}
        </Item>
        {team && (
          <>
            <ContactRow icon={PhoneCall} label="On call" editHref={canEditTeam ? teamHref : null}>
              {oncall && (isWebUrl(oncall) ? <a href={oncall} target="_blank" rel="noopener noreferrer" className="break-words underline-offset-4 hover:underline">{hostOf(oncall)}</a> : <span className="break-words">{oncall}</span>)}
            </ContactRow>
            <ContactRow icon={LifeBuoy} label="Support" editHref={canEditTeam ? teamHref : null}>
              {supportLabel && (supportUrl ? <a href={supportUrl} target="_blank" rel="noopener noreferrer" className="break-words underline-offset-4 hover:underline">{supportLabel}</a> : <span className="break-words">{supportLabel}</span>)}
            </ContactRow>
          </>
        )}
      </div>
    </Panel>
  );
}

const LINK_KINDS: Record<string, { label: string; icon: LucideIcon }> = {
  runbook: { label: "Runbook", icon: BookOpen },
  logs: { label: "Logs", icon: ScrollText },
  metrics: { label: "Metrics", icon: Activity },
  docs: { label: "Docs", icon: FileText },
};

export function OperationalLinksPanel({ links, settingsHref, canEdit }: { links: OperationalLink[]; settingsHref: string; canEdit: boolean }) {
  return (
    <Panel>
      <PanelHeader title="Operational links" />
      {links.length === 0 ? (
        <div className="flex items-start gap-3 px-4 py-3 text-sm">
          <Link2 className="mt-0.5 size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden />
          <p className="text-secondary">No links declared.{canEdit && <> <Link href={settingsHref} className={linkClass}>Add them in settings</Link></>}</p>
        </div>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {links.map((l) => {
            const kind = LINK_KINDS[l.kind] ?? { label: l.kind, icon: Link2 };
            const Icon = kind.icon;

            return (
              <li key={`${l.scope ?? ""}:${l.kind}`} className="flex items-center gap-3 px-4 py-2.5 text-sm">
                <Icon className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden />
                <span className="w-16 shrink-0 text-xs text-muted-foreground">{kind.label}</span>
                <a href={l.url} target="_blank" rel="noopener noreferrer" className="min-w-0 flex-1 truncate font-mono text-[13px] underline-offset-4 hover:underline">{hostOf(l.url)}</a>
                {l.scope && <Badge className="shrink-0 font-mono">{l.scope}</Badge>}
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

export function DependenciesPanel({ dependencies }: { dependencies: Dependency[] }) {
  return (
    <Panel>
      <PanelHeader title="Dependencies" />
      {dependencies.length === 0 ? (
        <div className="flex items-start gap-3 px-4 py-3 text-sm">
          <Boxes className="mt-0.5 size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden />
          <span className="text-secondary">No services declared in <span className="font-mono text-[13px]">platform.toml</span>.</span>
        </div>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {dependencies.map((d) => (
            <li key={d.name} className="flex items-center gap-3 px-4 py-2.5 text-sm">
              <Boxes className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden />
              <span className="min-w-0 flex-1 truncate font-mono text-[13px]">{d.name}</span>
              {d.provider && <Badge className="shrink-0 font-mono">{d.provider}</Badge>}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
