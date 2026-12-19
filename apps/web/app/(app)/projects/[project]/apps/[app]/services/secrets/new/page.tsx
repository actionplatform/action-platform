import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { loadApp } from "@/features/projects/load";
import { appScopeNames, SecretForm } from "@/features/services";

export const dynamic = "force-dynamic";

export default async function NewSecretPage({ params }: { params: Promise<{ project: string; app: string }> }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}`;
  const scopes = await appScopeNames(view.projectId, view.appId);

  return (
    <div className="space-y-4">
      <Link href={`${base}/services/secrets`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Secrets</Link>
      <SecretForm projectId={view.projectId} appId={view.appId} base={base} scopes={scopes} canWrite={!!view.can["secrets.write"]} />
    </div>
  );
}
