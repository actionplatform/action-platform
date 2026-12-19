import type { ReactNode } from "react";
import { PageHeader } from "@/components/layout/page";
import { SubNav } from "@/components/layout/sub-nav";
import { ORGANIZATION_PAGES, subNavPages } from "@/components/layout/nav";

export default function OrganizationLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <PageHeader title="Team" description="Who is in the organization, what they can reach and what is signed in as them." shortDescription="Members, teams, access, agent sessions, sign-ins." />
      <SubNav label="Team" pages={subNavPages(ORGANIZATION_PAGES)} />
      {children}
    </>
  );
}
