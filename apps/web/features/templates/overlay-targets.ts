import type { Grants } from "@/lib/permissions";

export function canApplyOverlay(permissions: Partial<Grants>, guarded: string[]): boolean {
  return !!permissions["app.configure"] && (!!permissions["app.release"] || guarded.length === 0);
}
