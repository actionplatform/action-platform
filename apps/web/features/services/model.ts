import type { LucideIcon } from "lucide-react";
import type { Schemas } from "@/lib/api";

export type ServiceCategory = "security" | "databases" | "storage" | "messaging" | "networking" | "observability" | "automation";

export type ServiceAvailability = "available" | "coming-soon";

export type ServiceCounts = Record<string, number>;

export type ServiceDefinition = {
  id: string;
  name: string;
  description: string;
  category: ServiceCategory;
  icon: LucideIcon;
  route: string;
  availability: ServiceAvailability;
  summarize?: (counts: ServiceCounts) => string | null;
};

export type AppServiceState = {
  serviceId: string;
  enabled: boolean;
  summary?: string;
  counts?: ServiceCounts;
};

export type ServiceFilters = { query: string; category: ServiceCategory | "" };

export const CATEGORY_LABELS: Record<ServiceCategory, string> = {
  security: "Security",
  databases: "Databases",
  storage: "Storage",
  messaging: "Messaging",
  networking: "Networking",
  observability: "Observability",
  automation: "Automation",
};

export const NO_FILTERS: ServiceFilters = { query: "", category: "" };

export function isCategory(value: string | null | undefined): value is ServiceCategory {
  return !!value && value in CATEGORY_LABELS;
}

export function categoriesOf(services: readonly ServiceDefinition[]): ServiceCategory[] {
  const present = new Set(services.map((s) => s.category));

  return (Object.keys(CATEGORY_LABELS) as ServiceCategory[]).filter((c) => present.has(c));
}

export function filterServices(services: readonly ServiceDefinition[], { query, category }: ServiceFilters): ServiceDefinition[] {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);

  return services.filter((s) => {
    if (category && s.category !== category) return false;

    const haystack = `${s.name} ${s.description}`.toLowerCase();

    return words.every((w) => haystack.includes(w));
  });
}

export function statesOf(items: Schemas["AppServiceView"][], services: readonly ServiceDefinition[]): AppServiceState[] {
  return services.map((service) => {
    const item = items.find((i) => i.kind === service.id);

    if (!item) return { serviceId: service.id, enabled: false };

    const counts = item.summary ?? {};

    return { serviceId: service.id, enabled: true, summary: service.summarize?.(counts) ?? undefined, counts };
  });
}

export function serviceHref(base: string, service: Pick<ServiceDefinition, "route">): string {
  return `${base}/services/${service.route}`;
}

export function splitServices(services: readonly ServiceDefinition[], states: readonly AppServiceState[]): { enabled: ServiceDefinition[]; available: ServiceDefinition[] } {
  const on = new Set(states.filter((s) => s.enabled).map((s) => s.serviceId));

  return {
    enabled: services.filter((s) => on.has(s.id) && s.availability === "available"),
    available: services.filter((s) => !on.has(s.id)),
  };
}

export function pluralize(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}
