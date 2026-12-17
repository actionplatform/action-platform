"use client";

import { Activity, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type { ProjectOption } from "./load";
import type { StreamStatus } from "./use-live-stream";

export function LiveBadge({ status }: { status: StreamStatus }) {
  if (status === "live") {
    return (
      <Badge tone="success" className="gap-1.5">
        <span aria-hidden className="size-1.5 animate-pulse rounded-full bg-status-ok motion-reduce:animate-none" />
        Live
      </Badge>
    );
  }

  if (status === "reconnecting" || status === "polling") return <Badge>Reconnecting</Badge>;

  return null;
}

export function ProjectPicker({ projects, project }: { projects: ProjectOption[]; project: string | null }) {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();

  if (projects.length === 0) return null;

  const change = (value: string) => {
    const next = new URLSearchParams(search.toString());
    next.delete("task");

    if (value) next.set("project", value);
    else next.delete("project");

    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname);
  };

  return (
    <Select
      aria-label="Project"
      className="w-full md:w-56"
      value={project ?? ""}
      onChange={change}
      options={[{ value: "", label: "All projects" }, ...projects.map((p) => ({ value: p.id, label: p.name }))]}
    />
  );
}

export function LiveError({ reason }: { reason: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();

  return (
    <div role="alert" className="flex min-h-[320px] flex-col items-center justify-center rounded-[10px] border border-dashed border-border px-6 text-center">
      <TriangleAlert className="size-6 text-secondary" strokeWidth={1.5} aria-hidden />
      <h2 className="mt-4 text-[17px] font-semibold">Couldn’t load Live</h2>
      <p className="mt-1 max-w-md text-sm text-secondary">{reason}</p>
      <Button className="mt-6" disabled={pending} onClick={() => start(() => router.refresh())}>{pending ? "Retrying…" : "Try again"}</Button>
    </div>
  );
}

export function NothingShared({ canManage }: { canManage: boolean }) {
  return (
    <EmptyState
      icon={Activity}
      title="Nothing is shared yet"
      text={canManage ? "Turn on Live in a project's Settings." : "Ask a project manager to turn on Live for a project."}
      action={canManage ? <Link href="/projects" className={cn(buttonVariants({ variant: "outline" }))}>Open Projects</Link> : undefined}
    />
  );
}
