import { cache } from "react";
import { type RuntimeTokenRow, type SecretAccessRow, type SecretRow, v1 } from "@/lib/v1";

export type Loaded<T> = { ok: true; data: T } | { ok: false };

async function settle<T>(run: () => Promise<T>): Promise<Loaded<T>> {
  try {
    return { ok: true, data: await run() };
  } catch {
    return { ok: false };
  }
}

export const appScopeNames = cache(async (projectId: string, appId: string): Promise<string[]> => {
  const { items } = await v1.scopes(projectId, appId).catch(() => ({ items: [] }));

  return items.map((s) => s.name);
});

export const appSecretRows = cache((projectId: string, appId: string): Promise<Loaded<SecretRow[]>> => settle(async () => (await v1.appSecrets(projectId, appId)).items));

export const appTokenRows = cache((projectId: string, appId: string): Promise<Loaded<RuntimeTokenRow[]>> => settle(async () => (await v1.runtimeTokens(projectId, appId)).items));

export const appAccessLog = cache((projectId: string, appId: string): Promise<Loaded<SecretAccessRow[]>> => settle(async () => (await v1.secretsAccessLog(projectId, appId)).items));
