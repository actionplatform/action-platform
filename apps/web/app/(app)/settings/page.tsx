import { redirect } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { PageTabs, pickTab, type PageTab } from "@/components/layout/page-tabs";
import { requireOrg } from "@/lib/session";
import { AiSection, GeneralSection, GitRulesSection } from "./general-section";
import { InstanceSection } from "./instance-section";

export const dynamic = "force-dynamic";

const TABS: PageTab[] = [
  { id: "general", label: "General" },
  { id: "git-rules", label: "Git rules" },
  { id: "ai", label: "AI" },
];

const STATUS: PageTab = { id: "status", label: "Status" };

export default async function SettingsPage({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const { session } = await requireOrg();
  if (!session.grants["settings.manage"]) redirect("/dashboard");
  const tabs = session.role === "owner" ? [...TABS, STATUS] : TABS;
  const tab = pickTab(tabs, (await searchParams).tab);

  return (
    <>
      <PageHeader title="Settings" description="The organization itself: its name, the identity commits are made with, the git-flow rules, AI and, for owners, how the platform runs its jobs." />
      <PageTabs label="Settings" tabs={tabs} active={tab} />
      {tab === "git-rules" ? <GitRulesSection /> : tab === "ai" ? <AiSection /> : tab === "status" ? <InstanceSection /> : <GeneralSection />}
    </>
  );
}
