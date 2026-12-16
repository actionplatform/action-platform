"use server";

import { isTeamRole } from "@/lib/permissions";
import { type HeldResult, heldOf } from "@/lib/held";
import { failed, type Result } from "@/lib/result";
import { revalidatePath } from "next/cache";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

function refresh(teamId?: string) {
  revalidatePath("/", "layout");
  revalidatePath("/projects");
  if (teamId) revalidatePath(`/organization/teams/${teamId}`);
}

export async function newTeam(name: string, description: string): Promise<Result<{ id: string }>> {
  try {
    await requireOrg();
    const team = await v1.createTeam(name, description);
    refresh();
    return { ok: true, data: { id: team.id } };
  } catch (e) {
    return failed(e);
  }
}

export type TeamContacts = { oncall: string; supportName: string; supportUrl: string };

export async function editTeam(teamId: string, name: string, description: string, contacts: TeamContacts): Promise<Result> {
  try {
    await requireOrg();
    await v1.updateTeam(teamId, name, description, { oncall: contacts.oncall, support_name: contacts.supportName, support_url: contacts.supportUrl });
    refresh(teamId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function removeTeam(teamId: string): Promise<Result> {
  try {
    await requireOrg();
    await v1.deleteTeam(teamId);
    refresh(teamId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function addMemberToTeam(teamId: string, userId: string, role: string): Promise<HeldResult> {
  try {
    await requireOrg();
    if (!isTeamRole(role)) throw new Error("unknown team role");
    const held = heldOf(await v1.addTeamMember(teamId, userId, role));
    refresh(teamId);
    return held ? { ok: true, held } : { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function changeTeamRole(teamId: string, userId: string, role: string): Promise<HeldResult> {
  try {
    await requireOrg();
    if (!isTeamRole(role)) throw new Error("unknown team role");
    const held = heldOf(await v1.setTeamMemberRole(teamId, userId, role));
    refresh(teamId);
    return held ? { ok: true, held } : { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function removeMemberFromTeam(teamId: string, userId: string): Promise<HeldResult> {
  try {
    await requireOrg();
    const held = heldOf(await v1.removeTeamMember(teamId, userId));
    refresh(teamId);
    return held ? { ok: true, held } : { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function setProjectTeam(teamId: string, projectId: string, assign: boolean): Promise<HeldResult> {
  try {
    await requireOrg();
    const held = heldOf(await v1.assignProjectTeam(projectId, assign ? teamId : null));
    refresh(teamId);
    return held ? { ok: true, held } : { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
