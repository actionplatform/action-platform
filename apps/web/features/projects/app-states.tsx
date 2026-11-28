"use client";

import { PackagePlus, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { Button } from "@/components/ui/button";

export function AppErrorState({ name, projectId, reason }: { name: string; projectId: string; reason: string | null }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  return (
    <div className="flex min-h-[420px] flex-col items-center justify-center rounded-lg border border-dashed border-border px-6 text-center">
      <TriangleAlert className="size-6 text-secondary" strokeWidth={1.5} />
      <h1 className="mt-4 text-[17px] font-semibold">Couldn’t load project</h1>
      <p className="mt-1 max-w-md text-sm text-secondary">Something went wrong while loading {name}.</p>
      {reason && <p className="mt-2 max-w-md font-mono text-xs text-muted-foreground">{reason}</p>}
      <div className="mt-6 flex gap-2">
        <Button disabled={pending} onClick={() => start(() => router.refresh())}>{pending ? "Retrying…" : "Try again"}</Button>
        <Link href={`/projects/${projectId}`}><Button variant="outline">Back to project</Button></Link>
      </div>
    </div>
  );
}

export function NotInstalledBanner({ projectId, appId, canInstall }: { projectId: string; appId: string; canInstall: boolean }) {
  return (
    <div role="status" className="mt-6 flex flex-col gap-3 rounded-lg border border-border bg-surface px-[18px] py-4 sm:flex-row sm:items-center">
      <PackagePlus className="size-5 shrink-0 text-secondary" strokeWidth={1.75} />
      <div className="min-w-0 flex-1 text-sm">
        <div className="font-medium">Not installed</div>
        <p className="mt-0.5 text-secondary">
          This repository has no <span className="font-mono text-[13px]">platform.toml</span>, so releases, deploys and checks have nothing to read yet. Installing the platform opens a pull request with platform.toml, git hooks, code quality and CI checks.
        </p>
        {!canInstall && <p className="mt-1 text-muted-foreground">Ask a project manager to install it, or run <span className="font-mono text-[13px]">action-platform install</span> in a checkout of the repository.</p>}
      </div>
      {canInstall && (
        <Link href={`/projects/${projectId}/adoption?app=${encodeURIComponent(appId)}`} className="shrink-0">
          <Button>Install the platform</Button>
        </Link>
      )}
    </div>
  );
}
