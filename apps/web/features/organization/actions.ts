"use server";

import { failed, type Result } from "@/lib/result";
import { revalidatePath } from "next/cache";
import { sessionCookie } from "@/lib/auth";
import { authApi } from "@/lib/auth-api";
import { type Role, ROLES, setActiveOrg } from "@/lib/orgs";
import { isTeamRole } from "@/lib/permissions";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export type InvitationSent = { id: string; emailState: string; emailError: string | null };

export type Seat = { teamId: string; role: string };

export async function inviteMember(email: string, role: Role, seats: Seat[] = []): Promise<Result<InvitationSent>> {
  await requireOrg();
  try {
    if (!ROLES.includes(role)) throw new Error("unknown role");
    if (seats.some((s) => !isTeamRole(s.role))) throw new Error("unknown team role");
    if (role === "member" && seats.length === 0) throw new Error("a member joins at least one team: pick a team and a role");
    const invitation = await v1.invite(email, role, role === "member" ? seats.map((s) => ({ team_id: s.teamId, role: s.role })) : []);
    revalidatePath("/", "layout");
    return { ok: true, data: { id: invitation.id, emailState: invitation.email_state ?? "off", emailError: invitation.email_error ?? null } };
  } catch (e) {
    return failed(e);
  }
}

export async function resendInvitation(id: string): Promise<Result<InvitationSent>> {
  await requireOrg();
  try {
    const invitation = await v1.resendInvitation(id);
    revalidatePath("/", "layout");
    return { ok: true, data: { id: invitation.id, emailState: invitation.email_state ?? "off", emailError: invitation.email_error ?? null } };
  } catch (e) {
    return failed(e);
  }
}


export async function revokeInvitation(id: string): Promise<Result> {
  await requireOrg();
  try {
    await v1.cancelInvitation(id);
    revalidatePath("/", "layout");
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}


export async function changeRole(userId: string, role: Role): Promise<Result> {
  await requireOrg();
  try {
    if (!ROLES.includes(role)) throw new Error("unknown role");
    await v1.setMemberRole(userId, role);
    revalidatePath("/", "layout");
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}


export async function kickMember(userId: string): Promise<Result> {
  await requireOrg();
  try {
    await v1.removeMember(userId);
    revalidatePath("/", "layout");
    revalidatePath("/", "layout");
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}


export async function addMember(input: { name: string; email: string; password: string; role: Role }): Promise<Result<{ existed: boolean; invitation: InvitationSent | null }>> {
  const { org } = await requireOrg();
  try {
    if (!ROLES.includes(input.role)) throw new Error("unknown role");
    const cookie = await sessionCookie();
    if (!cookie) throw new Error("sign in first");
    const added = await authApi.addMember({ cookie }, { organization_id: org.id, name: input.name, email: input.email, password: input.password, role: input.role });
    revalidatePath("/", "layout");
    revalidatePath("/", "layout");
    const invitation = added.invitation ? { id: added.invitation.id, emailState: added.invitation.email_state ?? "off", emailError: added.invitation.email_error ?? null } : null;
    return { ok: true, data: { existed: added.existed, invitation } };
  } catch (e) {
    return failed(e);
  }
}


export async function updateOrganization(input: { name?: string; slug?: string }): Promise<Result<{ name: string; slug: string }>> {
  await requireOrg();
  try {
    const data = await v1.updateOrganization(input);
    revalidatePath("/", "layout");
    return { ok: true, data: { name: data.name, slug: data.slug } };
  } catch (e) {
    return failed(e);
  }
}

export async function saveGitAuthor(author: { name: string; email: string }): Promise<Result<{ name: string; email: string }>> {
  await requireOrg();
  try {
    const data = await v1.setGitAuthor(author.name, author.email);
    revalidatePath("/", "layout");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}



export async function deleteOrganization(confirm: string, repositories: boolean, cloud: boolean): Promise<Result<{ job: string | null }>> {
  const { session, org } = await requireOrg();
  try {
    const data = await v1.deleteOrganization(org.id, confirm, repositories, cloud);
    const next = session.organizations.find((o) => o.id !== org.id);
    if (next) await setActiveOrg(next.id);
    revalidatePath("/", "layout");
    return { ok: true, data: { job: data?.job ?? null } };
  } catch (e) {
    return failed(e);
  }
}

export async function leaveOrganization(): Promise<Result<{ next: string | null }>> {
  const { session, org } = await requireOrg();
  try {
    await v1.leaveOrganization();
    const next = session.organizations.find((o) => o.id !== org.id);
    if (next) await setActiveOrg(next.id);
    revalidatePath("/", "layout");
    return { ok: true, data: { next: next?.id ?? null } };
  } catch (e) {
    return failed(e);
  }
}
