import type { Insights } from "@/lib/insights";
import { DeliveryView } from "./management-delivery";
import { OverviewView } from "./management-overview";
import { RiskView } from "./management-risk";
import type { ManagementTab, Period } from "./management-url";

export function ManagementView({ data, tab, base, period }: { data: Insights; tab: ManagementTab; base: string; period: Period }) {
  if (tab === "delivery") return <DeliveryView data={data} base={base} period={period} />;
  if (tab === "risk") return <RiskView data={data} base={base} period={period} />;
  return <OverviewView data={data} base={base} period={period} />;
}
