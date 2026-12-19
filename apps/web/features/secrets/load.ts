import { headers } from "next/headers";
import type { PluginCardData } from "@/features/plugins";
import { publicOrigin } from "@/lib/origin";
import { filledOptions } from "@/lib/plugin-cards";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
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
