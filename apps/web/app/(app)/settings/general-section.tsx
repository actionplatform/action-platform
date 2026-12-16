import { api } from "@/lib/api";
import { v1 } from "@/lib/v1";
import { gitAuthorOf } from "@/lib/org-settings";
import { requireOrg } from "@/lib/session";
import { DeleteOrganizationCard, GitflowCard, IdentityCard, LeaveOrganizationCard, OrganizationCard } from "@/features/organization";
import { AiSettingsCard } from "@/features/ai";
import { ChangeFlowCard } from "@/features/configuration";
import { ProtectionDefaultCard } from "@/features/protection";
import { TimezoneCard } from "@/features/freezes";
import { BackMergeModeCard } from "@/features/activity";
import { protectionDefaultOf } from "@/lib/protection";

export async function GeneralSection() {
  const { session, org } = await requireOrg();
  const canManage = !!session.grants["settings.manage"];
  const isOwner = session.role === "owner";
  const [author, projects, zone, owners] = await Promise.all([gitAuthorOf(), v1.projects(org.id).catch(() => []), v1.timezone().then((z) => z.timezone).catch(() => null), isOwner ? v1.members().then((m) => m.filter((x) => x.role === "owner").length).catch(() => 1) : Promise.resolve(0)]);

  return (
    <div className="space-y-5">
      <OrganizationCard name={org.name} slug={org.slug} role={session.role ?? ""} canManage={canManage} />
      <IdentityCard author={author} canManage={canManage} />
      <TimezoneCard initial={zone} canManage={canManage} />
      <LeaveOrganizationCard name={org.name} lastOwner={isOwner && owners <= 1} />
      <DeleteOrganizationCard slug={org.slug} name={org.name} isOwner={isOwner} projects={projects.length} apps={projects.reduce((n, p) => n + (p.apps?.length ?? 0), 0)} />
    </div>
  );
}

export async function GitRulesSection() {
  const { session } = await requireOrg();
  const canManage = !!session.grants["settings.manage"];
  const [protectionDefault, flow, backMerge] = await Promise.all([
    protectionDefaultOf(),
    v1.changeFlow().then((f) => f.mode).catch(() => null),
    v1.backMergeMode().then((d) => d.mode).catch(() => null),
  ]);
  let rules: { kinds: string[]; protected: string[]; types: string[] } | null = null;
  try {
    rules = await api.gitflowRules();
  } catch {}

  return (
    <div className="space-y-5">
      <GitflowCard rules={rules} />
      <ProtectionDefaultCard initial={protectionDefault} canManage={canManage} />
      <ChangeFlowCard initial={flow} canManage={canManage} />
      <BackMergeModeCard initial={backMerge} canManage={canManage} />
    </div>
  );
}

export async function AiSection() {
  const { session } = await requireOrg();
  const canManage = !!session.grants["settings.manage"];
  const settings = await v1.aiSettings().catch(() => null);

  return (
    <div className="space-y-5">
      <AiSettingsCard initial={settings} canManage={canManage} />
    </div>
  );
}
