"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { type RuntimeTokenIssuedRow, type SecretRow, v1 } from "@/lib/v1";

export async function writeSecret(projectId: string, appId: string, input: { id: string | null; name: string; value: string; scopes: string[] }): Promise<Result<SecretRow>> {
  await requireOrg();

  if (!input.value) return { ok: false, error: "Type the value." };

  if (input.scopes.length === 0) return { ok: false, error: "Pick at least one scope." };

  try {
    const row = input.id
      ? await v1.overwriteSecret(projectId, appId, input.id, { value: input.value, scopes: input.scopes })
      : await v1.createSecret(projectId, appId, { name: input.name.trim(), value: input.value, scopes: input.scopes });
    refreshProject(projectId);

    return { ok: true, data: row };
  } catch (e) {
    return failed(e);
  }
}

export async function retrySecret(projectId: string, appId: string, secretId: string, scope: string): Promise<Result<SecretRow>> {
  await requireOrg();

  try {
    const row = await v1.retrySecretScope(projectId, appId, secretId, scope);
    refreshProject(projectId);

    return { ok: true, data: row };
  } catch (e) {
    return failed(e);
  }
}

export async function removeSecret(projectId: string, appId: string, secretId: string): Promise<Result<SecretRow | null>> {
  await requireOrg();

  try {
    const held = await v1.deleteSecret(projectId, appId, secretId);
    refreshProject(projectId);

    return { ok: true, data: held };
  } catch (e) {
    return failed(e);
  }
}

export async function issueToken(projectId: string, appId: string, body: { scope: string; name: string; expires_in_days: number | null; allowed_cidrs: string[] }): Promise<Result<RuntimeTokenIssuedRow>> {
  await requireOrg();

  try {
    const issued = await v1.issueRuntimeToken(projectId, appId, body);
    refreshProject(projectId);

    return { ok: true, data: issued };
  } catch (e) {
    return failed(e);
  }
}

export async function revokeToken(projectId: string, appId: string, tokenId: string): Promise<Result<null>> {
  await requireOrg();

  try {
    await v1.revokeRuntimeToken(projectId, appId, tokenId);
    refreshProject(projectId);

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
