import { redirect } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { PluginSection } from "@/components/layout/plugin-section";
import { requireOrg } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function AdminPage() {
  const { session } = await requireOrg();
  if (!session.grants["org.manage"]) redirect("/dashboard");

  return (
    <>
      <PageHeader title="Admin" description="Every plugin the platform runs." />
      <PluginSection groups={["ci", "deploy", "observability", "notifications", "access", "other"]} title="Installed plugins" description="Every plugin this instance runs; most also show up under Connect." empty="The platform runs no plugins." />
    </>
  );
}
