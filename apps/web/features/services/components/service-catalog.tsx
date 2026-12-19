"use client";

import type { AppServiceState, ServiceFilters } from "../model";
import { SERVICES } from "../registry";
import { ServiceCatalogView } from "./service-catalog-view";

export function ServiceCatalog({ states, base, initial }: { states: readonly AppServiceState[]; base: string; initial?: ServiceFilters }) {
  return <ServiceCatalogView services={SERVICES} states={states} base={base} initial={initial} />;
}
