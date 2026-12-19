"use client";

import { useMemo } from "react";
import { useServiceFilters } from "../hooks/use-service-filters";
import { categoriesOf, filterServices, type ServiceDefinition, type ServiceFilters, serviceHref, splitServices, type AppServiceState } from "../model";
import { EnabledServiceRow } from "./enabled-service-row";
import { ServiceNoResults, ServiceNoServices } from "./service-empty-state";
import { ServiceCard } from "./service-card";
import { ServiceFilters as Filters } from "./service-filters";

export function ServiceCatalogView({ services, states, base, initial }: { services: readonly ServiceDefinition[]; states: readonly AppServiceState[]; base: string; initial?: ServiceFilters }) {
  const { search, setSearch, category, setCategory, filters, dirty, clear } = useServiceFilters(initial);
  const categories = useMemo(() => categoriesOf(services), [services]);
  const { enabled, available } = useMemo(() => splitServices(filterServices(services, filters), states), [services, states, filters]);
  const summaries = useMemo(() => new Map(states.map((s) => [s.serviceId, s.summary])), [states]);

  return (
    <div className="space-y-6">
      {services.length === 0 ? (
        <ServiceNoServices />
      ) : (
        <>
          <Filters search={search} onSearch={setSearch} category={category} onCategory={setCategory} categories={categories} dirty={dirty} onClear={clear} />
          {enabled.length === 0 && available.length === 0 && <ServiceNoResults onClear={clear} />}
          {enabled.length > 0 && (
            <section aria-labelledby="services-enabled" className="space-y-3">
              <h2 id="services-enabled" className="text-sm font-semibold">Enabled</h2>
              <ul className="space-y-2">
                {enabled.map((service) => (
                  <li key={service.id}><EnabledServiceRow service={service} href={serviceHref(base, service)} summary={summaries.get(service.id)} /></li>
                ))}
              </ul>
            </section>
          )}
          {available.length > 0 && (
            <section aria-labelledby="services-available" className="space-y-3">
              <h2 id="services-available" className="text-sm font-semibold">Available services</h2>
              <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {available.map((service) => (
                  <li key={service.id}><ServiceCard service={service} href={serviceHref(base, service)} /></li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </div>
  );
}
