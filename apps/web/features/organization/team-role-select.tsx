"use client";

import { Select } from "@/components/ui/select";

export type RoleOption = { id: string; label: string; description: string };

export function TeamRoleSelect({ subject, value, roles, disabled, onChange }: { subject: string; value: string; roles: RoleOption[]; disabled?: boolean; onChange: (role: string) => void }) {
  return <Select size="sm" className="w-36" aria-label={`Team role of ${subject}`} value={value} disabled={disabled} options={roles.map((r) => ({ value: r.id, label: r.label, hint: r.description }))} onChange={onChange} />;
}
