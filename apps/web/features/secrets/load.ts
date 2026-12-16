import { headers } from "next/headers";
import type { PluginCardData } from "@/features/plugins";
import { publicOrigin } from "@/lib/origin";
import { filledOptions } from "@/lib/plugin-cards";
import { requireOrg } from "@/lib/session";
import { type AppServicesRow, type RuntimeTokenRow, type SecretAccessRow, type SecretRow, v1 } from "@/lib/v1";
import { secretCards } from "./connections";

export async function secretConnectionCards(): Promise<{ plugins: PluginCardData[]; canManage: boolean }> {
  const { session, org } = await requireOrg();
  const canManage = !!session.grants["connect.manage"];

  if (!canManage) return { plugins: [], canManage };

  const { items, backends } = await v1.secretConnections();
  const issuer = publicOrigin(await headers());
  const filled = backends.map((b) => ({ ...b, options: filledOptions(b.options ?? [], issuer, org.slug) }));

  return { plugins: secretCards(filled, items), canManage };
}

export type AppSecrets = {
  services: AppServicesRow;
  secrets: SecretRow[];
  tokens: RuntimeTokenRow[];
  log: SecretAccessRow[];
  scopes: string[];
};

const NO_SERVICES: AppServicesRow = { items: [], available: [] };

export async function appSecrets(projectId: string, appId: string, canAudit: boolean): Promise<AppSecrets> {
  const services = await v1.appServices(projectId, appId).catch(() => NO_SERVICES);
  const scopes = (await v1.scopes(projectId, appId).catch(() => ({ items: [] }))).items.map((s) => s.name);

  if (!services.items.some((s) => s.kind === "secrets")) return { services, secrets: [], tokens: [], log: [], scopes };

  const [secrets, tokens, log] = await Promise.all([
    v1.appSecrets(projectId, appId).then((r) => r.items).catch(() => []),
    v1.runtimeTokens(projectId, appId).then((r) => r.items).catch(() => []),
    canAudit ? v1.secretsAccessLog(projectId, appId).then((r) => r.items).catch(() => []) : Promise.resolve([]),
  ]);

  return { services, secrets, tokens, log, scopes };
}
