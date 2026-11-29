import { PageHeader } from "@/components/layout/page";
import { PageTabs, pickTab, type PageTab } from "@/components/layout/page-tabs";
import { requireOrg } from "@/lib/session";
import { AiSection, GeneralSection, GitRulesSection } from "./general-section";

export const dynamic = "force-dynamic";

const TABS: PageTab[] = [
  { id: "general", label: "General" },
  { id: "git-rules", label: "Git rules" },
  { id: "ai", label: "AI" },
];

export default async function SettingsPage({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  await requireOrg();
  const tab = pickTab(TABS, (await searchParams).tab);

  return (
    <>
      <PageHeader title="Settings" description="The organization itself: its name, the identity commits are made with, the git-flow rules and AI." />
      <PageTabs label="Settings" tabs={TABS} active={tab} />
      {tab === "git-rules" ? <GitRulesSection /> : tab === "ai" ? <AiSection /> : <GeneralSection />}
    </>
  );
}
