import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { scopesOf } from "@/lib/scopes";
import { v1 } from "@/lib/v1";
import { loadApp } from "@/features/projects/load";
import { HealthCheckCard, ScopeForm } from "@/features/scopes";

export default async function EditScopePage({ params }: { params: Promise<{ project: string; app: string; name: string }> }) {
  const { project, app, name } = await params;
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}`;
  const [scopes, health] = await Promise.all([scopesOf(view.projectId, view.appId), v1.scopeHealth(view.projectId, view.appId).catch(() => null)]);
  const scope = scopes.items.find((s) => s.name === decodeURIComponent(name));
  if (!scope) notFound();
  const check = health?.items.find((h) => h.name === scope.name);
  return (
    <div className="space-y-4">
      <Link href={`${base}/scopes`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Scopes</Link>
      <ScopeForm projectId={view.projectId} appId={view.appId} base={base} vocabulary={scopes} scope={scope} canEdit={!!view.can["app.release"]} canManage={!!view.can["project.manage"]} />
      {check && <HealthCheckCard projectId={view.projectId} appId={view.appId} health={check} canManage={!!view.can["project.manage"]} />}
    </div>
  );
}
