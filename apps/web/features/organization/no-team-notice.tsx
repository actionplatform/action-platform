import { Users } from "lucide-react";

export function NoTeamNotice() {
  return (
    <div role="note" className="flex items-start gap-3 rounded-lg border border-border bg-surface px-4 py-3 text-sm">
      <Users className="mt-0.5 size-4 shrink-0 text-secondary" strokeWidth={1.75} />
      <div>
        <div className="font-medium">You are not in a team yet</div>
        <p className="mt-0.5 text-[13px] text-secondary">Projects belong to teams. Ask an owner, an admin or a team maintainer to add you to a team to see and work on its projects.</p>
      </div>
    </div>
  );
}
