import { loadApp } from "@/features/projects/load";
import { AccessLogTable, appAccessLog, ServiceLoadError, ServiceNoAccess } from "@/features/services";

export const dynamic = "force-dynamic";

export default async function AccessLogPage({ params }: { params: Promise<{ project: string; app: string }> }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;

  if (!view.can["secrets.audit"]) return <ServiceNoAccess text="Only someone with secrets.audit can read the access log." />;

  const log = await appAccessLog(view.projectId, view.appId);

  return log.ok ? <AccessLogTable rows={log.data} /> : <ServiceLoadError message="The access log could not be loaded." />;
}
