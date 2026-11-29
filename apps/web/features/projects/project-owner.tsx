import { Users } from "lucide-react";
import Link from "next/link";

export function ProjectOwner({ projectId, team, isAdmin }: { projectId: string; team: { id: string; name: string } | null; isAdmin: boolean }) {
  if (team) {
    return (
      <p className="mb-4 flex items-center gap-1.5 text-[13px] text-secondary">
        <Users className="size-3.5 shrink-0" strokeWidth={1.75} />
        <span>Owned by team <Link href={`/organization/teams/${team.id}`} className="text-foreground underline-offset-4 hover:underline">{team.name}</Link></span>
      </p>
    );
  }
  if (!isAdmin) return null;
  return (
    <p className="mb-4 flex items-center gap-1.5 text-[13px] text-secondary">
      <Users className="size-3.5 shrink-0" strokeWidth={1.75} />
      <span>No team owns this project, so only owners and admins can see it. <Link href={`/projects/${projectId}/settings`} className="text-foreground underline-offset-4 hover:underline">Assign a team</Link> to share it.</span>
    </p>
  );
}
