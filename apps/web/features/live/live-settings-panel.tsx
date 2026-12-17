import type { LiveSettingsRow } from "@/lib/v1";
import type { ProjectOption } from "./load";
import { ProjectVisibilityCard } from "./project-visibility-card";
import { RoleTable } from "./role-table";

type Props = { project: ProjectOption; initial: LiveSettingsRow; canManage: boolean; team?: { id: string; name: string } | null };

export function LiveSettingsPanel({ project, initial, canManage, team = null }: Props) {
  if (!canManage) return null;

  return (
    <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
      <ProjectVisibilityCard project={project} initial={initial} teamName={team?.name ?? null} />
      <RoleTable teamHref={team ? `/organization/teams/${team.id}` : "/organization/teams"} />
    </div>
  );
}
