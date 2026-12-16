import { headers } from "next/headers";
import { invitationsOf, membersPageOf } from "@/lib/orgs";
import { pageQuery } from "@/lib/page";
import { publicOrigin } from "@/lib/origin";
import { requireOrg } from "@/lib/session";
import { teamsOf } from "@/lib/teams";
import { v1 } from "@/lib/v1";
import { LeaveOrganizationCard, MembersPanel } from "@/features/organization";
import { RolesCard } from "@/features/organization";

export const dynamic = "force-dynamic";

export default async function MembersSettingsPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { session, org } = await requireOrg();
  const canManage = !!session.grants["org.manage"];
  const query = pageQuery(await searchParams, "members");
  const [members, invitations, catalog, teams] = await Promise.all([membersPageOf(query), canManage ? invitationsOf() : Promise.resolve([]), v1.access(), canManage ? teamsOf(org.id) : Promise.resolve([])]);
  const origin = publicOrigin(await headers());

  return (
    <div className="space-y-5">
      <MembersPanel
        roles={catalog.roles}
        teams={teams.map((t) => ({ id: t.id, name: t.name }))}
        teamRoles={catalog.team_roles.map((r) => ({ id: r.id, label: r.label, description: r.description }))}
        org={{ name: org.name, slug: org.slug }}
        paging={{ total: members.total, page: members.page, per: members.per }}
        members={members.items.map((m) => ({ id: m.id, userId: m.userId, name: m.name, email: m.email, role: m.role, teams: m.teams }))}
        invitations={invitations.map((i) => ({ id: i.id, email: i.email, login: i.login, teams: i.teams, teamRoles: i.teamRoles, role: i.role, inviter: i.inviter, expiresAt: i.expiresAt.toISOString(), emailState: i.emailState, emailError: i.emailError }))}
        me={session.user.id}
        canManage={canManage}
        origin={origin}
      />
      <RolesCard access={catalog} />
      {!session.grants["settings.manage"] && <LeaveOrganizationCard name={org.name} lastOwner={false} />}
    </div>
  );
}
