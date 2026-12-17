import type { LiveSettingsRow } from "@/lib/v1";
import type { ProjectOption } from "./load";
import { ProjectVisibilityCard } from "./project-visibility-card";
import { RoleTable } from "./role-table";

type Props = { project: ProjectOption; initial: LiveSettingsRow; canManage: boolean };

export function LiveSettingsPanel({ project, initial, canManage }: Props) {
  if (!canManage) return null;

  return (
    <>
      <ProjectVisibilityCard project={project} initial={initial} title="Live" />
      <RoleTable />
    </>
  );
}
