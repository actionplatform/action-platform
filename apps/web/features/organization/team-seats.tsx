"use client";

import { CheckIndicator } from "@/components/ui/check-indicator";
import { type RoleOption, TeamRoleSelect } from "./team-role-select";

export type SeatTeam = { id: string; name: string };
export type Seats = Record<string, string>;

export function TeamSeats({ teams, roles, seats, onChange, defaultRole = "developer" }: { teams: SeatTeam[]; roles: RoleOption[]; seats: Seats; onChange: (seats: Seats) => void; defaultRole?: string }) {
  if (teams.length === 0) return <p className="text-xs text-muted-foreground">A member joins at least one team. Create a team under Teams first.</p>;

  const toggle = (id: string) => {
    const next = { ...seats };
    if (id in next) delete next[id];
    else next[id] = defaultRole;
    onChange(next);
  };

  return (
    <ul className="divide-y divide-border-subtle rounded-md border border-border" aria-label="Teams">
      {teams.map((t) => {
        const picked = t.id in seats;
        return (
          <li key={t.id} className="flex items-center justify-between gap-3 px-3 py-2">
            <button type="button" role="checkbox" aria-checked={picked} onClick={() => toggle(t.id)} className="flex min-w-0 items-center gap-2 text-left text-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
              <CheckIndicator selected={picked} />
              <span className="truncate">{t.name}</span>
            </button>
            {picked && <TeamRoleSelect subject={t.name} value={seats[t.id]} roles={roles} onChange={(role) => onChange({ ...seats, [t.id]: role })} />}
          </li>
        );
      })}
    </ul>
  );
}
