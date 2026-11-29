import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ApiError } from "@/lib/api";
import { appPath } from "@/lib/app-routes";
import { AiFixTranscriptView } from "@/features/ai-fix";
import { aiFixOf } from "@/features/ai-fix/load";
import { loadApp } from "@/features/projects/load";

export default async function AiFixPage({ params }: { params: Promise<{ project: string; app: string; job: string }> }) {
  const { project, app, job } = await params;
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;
  const [run, transcript] = await aiFixOf(view.projectId, view.appId, job).catch((e) => {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  });
  return (
    <div className="space-y-4">
      <Link href={appPath(view.projectId, view.appId, "")} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> {view.name ?? "App"}</Link>
      <AiFixTranscriptView run={run} transcript={transcript} />
    </div>
  );
}
