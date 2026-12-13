"use client";

import { Archive, ArchiveRestore, ArrowUpRight, FolderInput, MoreHorizontal, Trash2, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { archiveProject } from "@/features/projects/actions";
import { Menu } from "@/components/ui/menu";
import { AssignTeamDialog, DeleteProjectDialog } from "./project-dialogs";
import { MoveAppsDialog } from "./move-apps-dialog";
import type { ProjectItem, TeamOption } from "./project-card";

export function ProjectActionsMenu({ project, teams, anyTeam, targets }: { project: ProjectItem; teams: TeamOption[]; anyTeam: boolean; targets: ProjectItem[] }) {
  const router = useRouter();
  const [confirm, setConfirm] = useState(false);
  const [assigning, setAssigning] = useState(false);
  const [moving, setMoving] = useState(false);
  const [, start] = useTransition();
  const toggleArchived = () =>
    start(async () => {
      const r = await archiveProject(project.id, !project.archived);
      if (r.ok) router.refresh();
    });

  return (
    <>
      <Menu
        label={`Actions for ${project.name}`}
        items={[
          { label: "Open project", icon: <ArrowUpRight className="size-4" strokeWidth={1.75} />, onSelect: () => router.push(`/projects/${project.id}`) },
          { label: "Assign to team", icon: <Users className="size-4" strokeWidth={1.75} />, onSelect: () => setAssigning(true) },
          ...(project.apps > 0 && targets.length > 0 ? [{ label: "Move apps…", icon: <FolderInput className="size-4" strokeWidth={1.75} />, onSelect: () => setMoving(true) }] : []),
          { label: project.archived ? "Reactivate project" : "Archive project", icon: project.archived ? <ArchiveRestore className="size-4" strokeWidth={1.75} /> : <Archive className="size-4" strokeWidth={1.75} />, onSelect: toggleArchived },
          "separator",
          { label: "Delete project", icon: <Trash2 className="size-4" strokeWidth={1.75} />, danger: true, onSelect: () => setConfirm(true) },
        ]}
        trigger={({ open, toggle, id }) => (
          <button
            type="button"
            title="More actions"
            aria-label={`More actions for ${project.name}`}
            aria-haspopup="menu"
            aria-expanded={open}
            aria-controls={id}
            onClick={toggle}
            className="flex size-11 items-center justify-center rounded-md text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground md:size-9"
          >
            <MoreHorizontal className="size-[18px]" strokeWidth={1.75} />
          </button>
        )}
      />
      <AssignTeamDialog key={project.teamId ?? ""} project={project} teams={teams} allowNone={anyTeam} open={assigning} onClose={() => setAssigning(false)} />
      <MoveAppsDialog open={moving} onClose={() => setMoving(false)} onMoved={() => { setMoving(false); router.refresh(); }} projectName={project.name} apps={project.appList} targets={targets} />
      <DeleteProjectDialog project={project} open={confirm} onClose={() => setConfirm(false)} onDeleted={() => router.refresh()} />
    </>
  );
}
