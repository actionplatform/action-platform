"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { checkOf, connectionOf, requestOf, type SecretCheck } from "./connections";

const REFUSED = "Only org.manage can change the secrets connection.";

async function manager(): Promise<boolean> {
  const { session } = await requireOrg();

  return !!session.grants["org.manage"];
}

export async function saveSecretConnection(slug: string, values: Record<string, unknown>): Promise<Result<null>> {
  if (!(await manager())) return { ok: false, error: REFUSED };

  const request = requestOf(slug, values);

  try {
    const { items } = await v1.secretConnections();
    const current = connectionOf(items, slug);
    let id: string;

    if (current) {
      const { name, account, region, role, options } = request;
      await v1.changeSecretConnection(current.id, { name, account, region, role, options });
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
