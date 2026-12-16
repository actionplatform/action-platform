import type { ReactNode } from "react";
import { SubNav } from "@/components/layout/sub-nav";
import { LIVE_PAGES, subNavPages, visiblePages } from "@/components/layout/nav";
import { requireOrg } from "@/lib/session";

export default async function LiveLayout({ children }: { children: ReactNode }) {
  const { session } = await requireOrg();

  return (
    <>
      <SubNav label="Live" pages={subNavPages(visiblePages(LIVE_PAGES, session.grants))} />
      {children}
    </>
  );
}
