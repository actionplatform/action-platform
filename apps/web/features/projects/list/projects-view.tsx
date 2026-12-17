"use client";

import { usePathname, useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { PageFooter } from "@/components/ui/data-table";
import { CARD_PER, CARD_PER_PAGE } from "@/lib/page";
import { useResetPage } from "@/lib/use-page-reset";
import { usePaged } from "@/lib/use-paged";
import { NewProjectDialog } from "./new-project-form";
import { ProjectCard, type ProjectItem, type TeamOption } from "./project-card";
import { ProjectsEmptyState, ProjectsNoResults } from "./projects-empty-state";
import { ProjectsToolbar, type ShownId, type SortId } from "./projects-toolbar";

const PAGE_KEY = "projects";

export function ProjectsView({ projects, teams, anyTeam, canCreate, inNoTeam, shown = "exclude" }: { projects: ProjectItem[]; teams: TeamOption[]; anyTeam: boolean; canCreate: boolean; inNoTeam: boolean; shown?: ShownId }) {
  const router = useRouter();
  const pathname = usePathname();
  const onShown = (next: ShownId) => router.push(next === "exclude" ? pathname : `${pathname}?archived=${next}`);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortId>("updated-desc");
  const [creating, setCreating] = useState(false);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = projects.filter((p) => !q || p.name.toLowerCase().includes(q) || p.slug.toLowerCase().includes(q));
    const by: Record<SortId, (a: ProjectItem, b: ProjectItem) => number> = {
      "updated-desc": (a, b) => b.updatedAt.localeCompare(a.updatedAt),
      "updated-asc": (a, b) => a.updatedAt.localeCompare(b.updatedAt),
      "name-asc": (a, b) => a.name.localeCompare(b.name),
      "name-desc": (a, b) => b.name.localeCompare(a.name),
    };
    return [...list].sort(by[sort]);
  }, [projects, query, sort]);

  const page = usePaged(visible, PAGE_KEY, CARD_PER);
  useResetPage(PAGE_KEY, query, sort);

  if (projects.length === 0 && shown === "exclude") {
    return (
      <>
        <ProjectsEmptyState inNoTeam={inNoTeam} onCreate={canCreate ? () => setCreating(true) : undefined} />
        <NewProjectDialog open={creating} onClose={() => setCreating(false)} teams={teams} anyTeam={anyTeam} />
      </>
    );
  }

  return (
    <>
      <ProjectsToolbar query={query} onQuery={setQuery} sort={sort} onSort={setSort} shown={shown} onShown={onShown} />
      {visible.length === 0 ? (
        <ProjectsNoResults query={query.trim()} onClear={() => setQuery("")} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-4 xl:grid-cols-3">
            {page.items.map((p) => <ProjectCard key={p.id} project={p} teams={teams} anyTeam={anyTeam} targets={projects.filter((t) => t.id !== p.id && t.canManage && !t.tearingDown && !t.archived)} />)}
          </div>
          <div className="mt-4 overflow-hidden rounded-lg border border-border bg-surface">
            <PageFooter paging={page} noun={["project", "projects"]} pageKey={PAGE_KEY} sizes={CARD_PER_PAGE} shown={page.items.length} />
          </div>
        </>
      )}
    </>
  );
}
