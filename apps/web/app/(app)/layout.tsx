import { cookies } from "next/headers";
import { type ReactNode, Suspense } from "react";
import { PageTransition } from "@/components/layout/page-transition";
import { ScopeProvider } from "@/components/layout/scope";
import { BottomNav } from "@/components/layout/bottom-nav";
import { Sidebar } from "@/components/layout/sidebar";
import { VersionList } from "@/components/layout/version-list";
import { api } from "@/lib/api";
import { RAIL_COOKIE, railFromCookie } from "@/lib/rail";
import { WEB_VERSION } from "@/lib/sentry";
import { orgsOf } from "@/lib/orgs";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { badgeCount } from "@/features/approvals";

async function ApiVersions() {
  try {
    const v = await api.version();
    return <VersionList versions={{ web: WEB_VERSION, api: v.api, lib: v.version }} />;
  } catch {
    return <VersionList versions={{ web: WEB_VERSION, api: "—", lib: "—" }} />;
  }
}

async function toDecide(): Promise<number> {
  try {
    return badgeCount((await v1.approvals("pending")).counts);
  } catch {
    return 0;
  }
}

export default async function AppLayout({ children }: { children: ReactNode }) {
  const [{ session, org }, orgs, jar, pending] = await Promise.all([requireOrg(), orgsOf(), cookies(), toDecide()]);
  const expanded = railFromCookie(jar.get(RAIL_COOKIE)?.value);
  const versions = <Suspense fallback={<VersionList versions={{ web: WEB_VERSION, api: "—", lib: "—" }} />}><ApiVersions /></Suspense>;

  return (
    <ScopeProvider>
      <div className="min-h-screen bg-background md:flex">
        <Sidebar versions={versions} user={{ name: session.user.name, email: session.user.email }} org={org} orgs={orgs} defaultExpanded={expanded} counts={{ "/approvals": pending }} showAdmin={session.role === "owner" || !!session.grants["org.manage"]} />
        <main className="min-h-screen pb-[calc(88px+env(safe-area-inset-bottom))] md:min-w-0 md:flex-1 md:pb-0">
          <div className="w-full px-4 py-5 md:px-8 md:py-8 xl:px-9 xl:pt-9 xl:pb-16"><PageTransition>{children}</PageTransition></div>
        </main>
        <BottomNav />
      </div>
    </ScopeProvider>
  );
}
