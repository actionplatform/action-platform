import Link from "next/link";
import { cn } from "@/lib/utils";

const TABS = [
  { id: "apps", label: "Apps", path: "" },
  { id: "security", label: "Security", path: "/security" },
  { id: "context", label: "Context", path: "/context" },
  { id: "overview", label: "Overview", path: "/insights?tab=overview" },
  { id: "delivery", label: "Delivery", path: "/insights?tab=delivery" },
  { id: "risk", label: "Risk", path: "/insights?tab=risk" },
] as const;

export type ProjectTab = (typeof TABS)[number]["id"];

export function ProjectTabs({ projectId, active }: { projectId: string; active: ProjectTab }) {
  return (
    <nav aria-label="Project" className="-mx-4 mb-5 overflow-x-auto border-b border-border px-4 md:mx-0 md:px-0 snap-x [scrollbar-width:none] [&::-webkit-scrollbar]:hidden max-md:[mask-image:linear-gradient(to_right,#000_calc(100%-24px),transparent)]">
      <ul className="flex gap-1">
        {TABS.map((t) => (
          <li key={t.id} className="shrink-0 snap-start">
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
