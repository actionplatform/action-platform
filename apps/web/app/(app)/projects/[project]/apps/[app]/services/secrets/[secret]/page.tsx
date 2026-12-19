import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { loadApp } from "@/features/projects/load";
import { appScopeNames, appSecretRows, SecretForm, ServiceLoadError } from "@/features/services";

export const dynamic = "force-dynamic";

export default async function EditSecretPage({ params }: { params: Promise<{ project: string; app: string; secret: string }> }) {
  const { project, app, secret } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}`;
  const [rows, scopes] = await Promise.all([appSecretRows(view.projectId, view.appId), appScopeNames(view.projectId, view.appId)]);

  if (!rows.ok) return <ServiceLoadError message="The secret could not be loaded." />;

  const row = rows.data.find((s) => s.id === decodeURIComponent(secret));

  if (!row) notFound();

  return (
    <div className="space-y-4">
      <Link href={`${base}/services/secrets`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Secrets</Link>
      <SecretForm projectId={view.projectId} appId={view.appId} base={base} scopes={scopes} secret={row} canWrite={!!view.can["secrets.write"]} />
    </div>
  );
}
