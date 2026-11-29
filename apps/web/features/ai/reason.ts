import type { AiSettingsRow } from "@/lib/v1";

export type AiStatus = { available: true } | { available: false; reason: string };

export const AI_OFF = "AI is turned off for this organization.";
export const AI_NO_KEY = "No API key saved.";

export function aiStatusOf(settings: Pick<AiSettingsRow, "available" | "enabled" | "has_key">): AiStatus {
  if (settings.available) return { available: true };
  if (!settings.enabled) return { available: false, reason: AI_OFF };
  if (!settings.has_key) return { available: false, reason: AI_NO_KEY };
  return { available: false, reason: "AI is not available for this organization." };
}

export function aiStatusFailed(e: unknown): AiStatus {
  const message = e instanceof Error && e.message ? e.message : "the request failed";
  return { available: false, reason: `AI settings could not be read: ${message}` };
}
