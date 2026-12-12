import type { PluginCardData } from "@/features/plugins";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { secretCards } from "./connections";

export async function secretConnectionCards(): Promise<{ plugins: PluginCardData[]; canManage: boolean }> {
  const { session } = await requireOrg();
  const canManage = !!session.grants["org.manage"];

  if (!canManage) return { plugins: [], canManage };

  const { items, backends } = await v1.secretConnections();

  return { plugins: secretCards(backends, items), canManage };
}
