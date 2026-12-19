import { cache } from "react";
import { v1 } from "@/lib/v1";
import { type AppServiceState, statesOf } from "./model";
import { SERVICES } from "./registry";

export type ServiceStates = { ok: true; states: AppServiceState[] } | { ok: false };

export const appServiceStates = cache(async (projectId: string, appId: string): Promise<ServiceStates> => {
  try {
    const { items } = await v1.appServices(projectId, appId);

    return { ok: true, states: statesOf(items, SERVICES) };
  } catch {
    return { ok: false };
  }
});
