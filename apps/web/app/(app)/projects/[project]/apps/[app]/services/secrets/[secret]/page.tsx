import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { loadApp } from "@/features/projects/load";
import { SecretForm } from "@/features/secrets";
import { appSecrets } from "@/features/secrets/load";

export const dynamic = "force-dynamic";

export default async function EditSecretPage({ params }: { params: Promise<{ project: string; app: string; secret: string }> }) {
  const { project, app, secret } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}`;
  const canManage = !!view.can["secrets.manage"];
  const data = await appSecrets(view.projectId, view.appId, canManage);
  const row = data.secrets.find((s) => s.id === decodeURIComponent(secret));

  if (!row) notFound();

  return (
    <div className="space-y-4">
      <Link href={`${base}/services`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Services</Link>
      <SecretForm projectId={view.projectId} appId={view.appId} base={base} scopes={data.scopes} secret={row} canManage={canManage} />
    </div>
  );
}
