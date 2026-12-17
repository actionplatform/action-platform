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
import { toDecide } from "@/features/approvals/load";
import { runningCount } from "@/features/live/load";

async function ApiVersions() {
  try {
    const v = await api.version();
    return <VersionList versions={{ web: WEB_VERSION, api: v.api, lib: v.version }} />;
  } catch {
    return <VersionList versions={{ web: WEB_VERSION, api: "—", lib: "—" }} />;
  }
}

export default async function AppLayout({ children }: { children: ReactNode }) {
  const [{ session, org }, orgs, jar, pending, running] = await Promise.all([requireOrg(), orgsOf(), cookies(), toDecide(), runningCount()]);
  const expanded = railFromCookie(jar.get(RAIL_COOKIE)?.value);
  const versions = <Suspense fallback={<VersionList versions={{ web: WEB_VERSION, api: "—", lib: "—" }} />}><ApiVersions /></Suspense>;

  return (
    <ScopeProvider>
      <div className="min-h-screen bg-background md:flex">
        <Sidebar versions={versions} user={{ name: session.user.name, email: session.user.email }} org={org} orgs={orgs} defaultExpanded={expanded} counts={{ "/approvals": pending, "/live": running }} grants={session.grants} />
        <main className="min-h-screen min-w-0 pb-[calc(88px+env(safe-area-inset-bottom))] md:min-w-0 md:flex-1 md:pb-0">
          <div className="w-full min-w-0 px-4 py-5 md:px-8 md:py-8 xl:px-9 xl:pt-9 xl:pb-16"><PageTransition>{children}</PageTransition></div>
        </main>
        <BottomNav grants={session.grants} />
      </div>
    </ScopeProvider>
  );
}
