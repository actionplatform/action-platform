import Link from "next/link";
import { cn } from "@/lib/utils";

const TABS = [
  { id: "apps", label: "Apps", path: "" },
  { id: "security", label: "Security", path: "/security" },
] as const;

export type ProjectTab = (typeof TABS)[number]["id"];

export function ProjectTabs({ projectId, active }: { projectId: string; active: ProjectTab }) {
  return (
    <nav aria-label="Project" className="mb-5 border-b border-border">
      <ul className="flex gap-1">
        {TABS.map((t) => (
          <li key={t.id} className="shrink-0">
            <Link
              href={`/projects/${projectId}${t.path}`}
              aria-current={t.id === active ? "page" : undefined}
              className={cn("-mb-px flex h-11 items-center border-b-2 px-3 text-sm", t.id === active ? "border-foreground text-foreground" : "border-transparent text-secondary hover:text-foreground")}
            >
              {t.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
