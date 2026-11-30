import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { PolicyEditor } from "@/features/approval-policies";

export const dynamic = "force-dynamic";

export default async function PoliciesPage({ searchParams }: { searchParams: Promise<{ project?: string | string[] }> }) {
  const { org } = await requireOrg();
  const raw = (await searchParams).project;
  const project = (Array.isArray(raw) ? raw[0] : raw) || null;
  let error: string | null = null;
  const [policy, preview, projects, members] = await Promise.all([
    v1.approvalPolicies(project).catch((e) => { error = failed(e).error; return null; }),
    v1.approvalPreview(project).catch(() => ({ items: [] })),
    v1.projects(org.id).catch(() => []),
    v1.members().catch(() => []),
  ]);

  return (
    <>
      <PageHeader title="Policies" description="For each action: whether it waits for an approval, which roles of the project's team approve it, and how many approvals it needs." shortDescription="Who approves each action." />
      {policy ? (
        <PolicyEditor
          key={project ?? "organization"}
          policy={policy}
          preview={preview.items}
          project={project}
          projects={projects.map((p) => ({ id: p.id, name: p.name }))}
          people={members.map((m) => ({ user_id: m.user_id, name: m.name }))}
        />
      ) : (
        <p role="alert" className="text-sm text-status-bad">{error ?? "The policies could not be loaded."}</p>
      )}
    </>
  );
}
