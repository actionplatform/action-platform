import { ArrowRight } from "lucide-react";
import { cookies } from "next/headers";
import Link from "next/link";
import type { ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { type Dashboard, dashboardOf, type Insights, insightsOf } from "@/lib/insights";
import { failed } from "@/lib/result";
import { isAdmin } from "@/lib/permissions";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { DASHBOARD_TABS, DashboardError, DashboardView, dashboardTabOf, defaultTab, InsightsTabs, ManagementView, pageOf, PeriodPicker, periodOf, ViewerZone, ZONE_COOKIE } from "@/features/insights";

export const dynamic = "force-dynamic";

const BASE = "/dashboard";

function DashboardHeader({ greeting, aside }: { greeting?: ReactNode; aside: ReactNode }) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-[34px] font-semibold leading-[42px]">Dashboard</h1>
        {greeting && <p className="mt-1 truncate text-[17px] text-secondary">{greeting}</p>}
      </div>
      {aside}
    </header>
  );
}

export default async function DashboardPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const query = await searchParams;
  const { session, org } = await requireOrg();
  const first = session.user.name.trim().split(/\s+/)[0] || session.user.name;
  const me = query.tab || isAdmin(session.role) ? null : await v1.me().catch(() => null);
  const tab = dashboardTabOf(query.tab, defaultTab(session.role, (me?.teams ?? []).map((t) => t.role)));
  const period = periodOf(query.period);
  const zone = (await cookies()).get(ZONE_COOKIE)?.value;

  let today: Dashboard | null = null;
  let insights: Insights | null = null;
  let error: string | null = null;
  try {
    if (tab === "today") today = await dashboardOf(zone);
    else insights = await insightsOf("org", tab, period, pageOf(query.page));
  } catch (e) {
    error = failed(e).error;
  }

  const aside =
    tab === "today" ? (
      <Link href="/projects" className={buttonVariants({ variant: "outline", size: "lg", className: "shrink-0 self-start" })}>
        View projects
        <ArrowRight className="size-4" strokeWidth={1.75} aria-hidden />
      </Link>
    ) : (
      <PeriodPicker base={BASE} tab={tab} period={period} />
    );

  return (
    <div className="space-y-6 xl:space-y-7">
      <ViewerZone current={zone} />
      <div className="space-y-4">
        <DashboardHeader greeting={`Welcome back, ${first}`} aside={aside} />
        <InsightsTabs label="Dashboard" base={BASE} tabs={DASHBOARD_TABS} active={tab} period={period} />
      </div>
      {today ? <DashboardView key={org.id} data={today} orgId={org.id} /> : insights && tab !== "today" ? <ManagementView data={insights} tab={tab} base={BASE} period={period} /> : <DashboardError reason={error ?? ""} />}
    </div>
  );
}
