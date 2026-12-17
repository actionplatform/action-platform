"use client";

import { TriangleAlert, Trash2, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AssignTeamDialog, DeleteProjectDialog, type ProjectRef, type TeamChoice } from "./project-dialogs";

type Props = { project: ProjectRef; teamName: string | null; teams: TeamChoice[]; anyTeam: boolean; live?: ReactNode; agents?: ReactNode };

export function ProjectSettings({ project, teamName, teams, anyTeam, live, agents }: Props) {
  const router = useRouter();
  const [assigning, setAssigning] = useState(false);
  const [confirm, setConfirm] = useState(false);

  return (
    <div className="min-w-0 space-y-5">
      <section aria-label="Owning team" className="flex min-h-[76px] min-w-0 flex-col gap-3 rounded-lg border border-border bg-surface px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 flex-wrap items-center gap-3">
          <Users className="size-5 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
          <h2 className="text-[15px] font-semibold">Owning team</h2>
          {teamName ? <Badge className="max-w-full truncate">{teamName}</Badge> : <span className="text-sm text-secondary">No team assigned</span>}
        </div>
        <Button variant="outline" className="min-h-11 w-full sm:min-h-9 sm:w-auto" onClick={() => setAssigning(true)}>{teamName ? "Change team" : "Assign to team"}</Button>
      </section>
      {live}
      {agents}
      <section aria-label="Danger zone" className="flex min-h-24 min-w-0 flex-col gap-4 rounded-lg border border-status-bad/30 bg-status-bad/5 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <TriangleAlert className="mt-0.5 size-5 shrink-0 text-status-bad" strokeWidth={1.75} aria-hidden />
          <div className="min-w-0">
            <h2 className="text-[15px] font-semibold">Danger zone</h2>
            <p className="mt-0.5 text-[13px] text-secondary">Deleting this project permanently removes all its apps. This cannot be undone.</p>
          </div>
        </div>
        <Button variant="outline" className="min-h-11 w-full border-status-bad/50 text-status-bad hover:border-status-bad hover:bg-status-bad/10 sm:min-h-9 sm:w-auto" onClick={() => setConfirm(true)}>
          <Trash2 className="size-4" strokeWidth={1.75} aria-hidden />
          Delete project
        </Button>
      </section>
      <AssignTeamDialog key={project.teamId ?? ""} project={project} teams={teams} allowNone={anyTeam} open={assigning} onClose={() => setAssigning(false)} onSaved={() => router.refresh()} />
      <DeleteProjectDialog project={project} open={confirm} onClose={() => setConfirm(false)} onDeleted={() => router.push("/projects")} />
    </div>
  );
}
