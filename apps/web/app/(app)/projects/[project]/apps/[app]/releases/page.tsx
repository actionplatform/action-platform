import { ciOf, runOfRelease } from "@/lib/ci";
import { pageQuery } from "@/lib/page";
import { releasesPage } from "@/lib/releases";
import { loadApp } from "@/features/projects/load";
import { aiStatus } from "@/features/ai/load";
import { ReleasesTable } from "@/features/releases";

function releaseRefs(items: { tag: string; version: string; sha: string | null }[]): { refs: string[]; shas: string[] } {
  return {
    refs: items.flatMap((r) => (r.version ? [r.tag, r.version] : [r.tag])),
    shas: items.flatMap((r) => (r.sha ? [r.sha] : [])),
  };
}

export default async function ReleasesPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const { page, per } = pageQuery(await searchParams);
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;
  const [releases, ai] = await Promise.all([releasesPage(view.projectId, view.appId, page, per), aiStatus()]);
  const ci = await ciOf(view.projectId, view.appId, 1, 100, releaseRefs(releases.items)).catch(() => null);
  const canRelease = !!view.can["app.release"] && !!view.repositoryUrl;
  const runs = ci && ci.link.kind !== "none" ? Object.fromEntries(releases.items.map((r) => [r.tag, runOfRelease(ci.runs, r)])) : undefined;
  return <ReleasesTable page={releases} repositoryUrl={view.repositoryUrl} base={`/projects/${view.projectId}/apps/${view.appId}`} newHref={canRelease ? `/projects/${view.projectId}/apps/${view.appId}/releases/new` : null} ci={runs} notes={canRelease ? { projectId: view.projectId, appId: view.appId, ai } : null} />;
}
