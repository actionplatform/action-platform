"use client";

import { Eye } from "lucide-react";
import { PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { ProjectPicker } from "./live-parts";
import type { ProjectOption, Sharing } from "./load";
import { ProjectVisibilityCard } from "./project-visibility-card";
import { RoleTable } from "./role-table";

type Props = { sharing: Sharing[]; project: string | null };

export function VisibilityView({ sharing, project }: Props) {
  const projects: ProjectOption[] = sharing.map((s) => s.project);
  const shown = project ? sharing.filter((s) => s.project.id === project) : sharing;

  return (
    <>
      <PageHeader title="Visibility" description="Choose, per project, who sees activity on the web and how much. Prompts and skill bodies are never sent." shortDescription="Who sees activity, per project." actions={<ProjectPicker projects={projects} project={project} />} />
      {shown.length === 0 ? (
        <EmptyState icon={Eye} title="No projects to manage" text="Live is shared per project by the people who manage it." />
      ) : (
        <div className="flex max-w-[860px] flex-col gap-4">
          {shown.map((s) => <ProjectVisibilityCard key={s.project.id} project={s.project} initial={s.settings} />)}
          <RoleTable />
        </div>
      )}
    </>
  );
}
