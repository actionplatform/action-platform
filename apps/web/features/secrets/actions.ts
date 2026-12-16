"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { type RuntimeTokenIssuedRow, type SecretRow, v1 } from "@/lib/v1";
import { changeOf, checkOf, connectionOf, optionsOf, requestOf, type SecretCheck } from "./connections";

const REFUSED = "Only connect.manage can change the secrets connection.";

async function manager(): Promise<boolean> {
  const { session } = await requireOrg();

  return !!session.grants["connect.manage"];
}

export async function saveSecretConnection(slug: string, values: Record<string, unknown>): Promise<Result<null>> {
  if (!(await manager())) return { ok: false, error: REFUSED };

  try {
    const { items, backends } = await v1.secretConnections();
    const backend = backends.find((b) => b.slug === slug);
    const options = backend ? optionsOf(backend) : [];
    const request = requestOf(options, slug, values);
    const current = connectionOf(items, slug);
    let id: string;

    if (current) {
      await v1.changeSecretConnection(current.id, changeOf(options, request));
      id = current.id;

      if (request.default && !current.is_default) await v1.defaultSecretConnection(id);
    } else {
      id = (await v1.createSecretConnection(request)).id;
    }

    await v1.testSecretConnection(id).catch(() => undefined);
    revalidatePath("/connect/secrets");

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function testSecretConnection(slug: string): Promise<Result<SecretCheck>> {
  if (!(await manager())) return { ok: false, error: REFUSED };

  try {
    const { items } = await v1.secretConnections();
    const current = connectionOf(items, slug);

    if (!current) return { ok: false, error: "Configure the connection first." };

    const check = checkOf(await v1.testSecretConnection(current.id));
    revalidatePath("/connect/secrets");

    return { ok: true, data: check };
  } catch (e) {
    return failed(e);
  }
}

export async function setService(projectId: string, appId: string, kind: string, on: boolean): Promise<Result<null>> {
  await requireOrg();

  try {
    if (on) await v1.enableService(projectId, appId, kind);
    else await v1.disableService(projectId, appId, kind);

    refreshProject(projectId);

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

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
