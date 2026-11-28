import { ROLES } from "@/lib/permissions";

function atLeast(role: string | null, minimum: (typeof ROLES)[number]): boolean {
  const have = ROLES.findIndex((r) => r === role);
  return have !== -1 && have <= ROLES.indexOf(minimum);
}

export const canScan = (role: string | null) => atLeast(role, "developer");
export const canAcceptRisk = (role: string | null) => atLeast(role, "admin");
