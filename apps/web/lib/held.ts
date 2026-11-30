import type { Held } from "./types";

export type Settled<T> = { ok: true; data: T } | { ok: true; held: Held };
export type HeldResult<T = null> = Settled<T> | { ok: false; error: string };

export function approvalPath(id: string): string {
  return `/approvals/${encodeURIComponent(id)}`;
}

export function heldOf(value: unknown): Held | null {
  if (!value || typeof value !== "object" || "job" in value) return null;
  const { approval, message } = value as Record<string, unknown>;
  return typeof approval === "string" && approval && typeof message === "string" ? { approval, message } : null;
}

export function settle<T>(value: T | Held): Settled<T> {
  const held = heldOf(value);
  return held ? { ok: true, held } : { ok: true, data: value as T };
}

