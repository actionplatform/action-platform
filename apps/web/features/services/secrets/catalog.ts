import type { Schemas } from "@/lib/api";

type Token = Schemas["RuntimeTokenView"];

export type TokenState = "active" | "expired" | "revoked";
export type Tone = "success" | "warning" | "danger" | "neutral";

export const SECRET_NAME = /^[A-Za-z_][A-Za-z0-9_.-]*$/;

export function tokenState(token: Token, now = Date.now()): TokenState {
  if (token.revoked_at) return "revoked";

  if (token.expires_at && new Date(token.expires_at).getTime() <= now) return "expired";

  return "active";
}

export function scopeTone(state: string): Tone {
  if (state === "applied") return "success";

  if (state === "failed") return "danger";

  return state === "pending" ? "warning" : "neutral";
}

export function networksOf(text: string): string[] {
  return [...new Set(text.split(/[\s,]+/).map((part) => part.trim()).filter(Boolean))];
}

export function expiryOf(text: string): number | null {
  const days = Number(text.trim());

  return text.trim() && Number.isInteger(days) && days > 0 ? days : null;
}

export function runtimeEnv(token: string, url: string): string {
  return `AP_RUNTIME_TOKEN=${token}\nAP_API_URL=${url}`;
}
