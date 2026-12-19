import { KeyRound } from "lucide-react";
import { describe, expect, it } from "vitest";
import type { Schemas } from "@/lib/api";
import { categoriesOf, filterServices, isCategory, type ServiceDefinition, serviceHref, splitServices, statesOf } from "./model";
import { secretsService, secretsSummary } from "./secrets/definition";

const queue: ServiceDefinition = { id: "queues", name: "Queues", description: "Send messages between apps.", category: "messaging", icon: KeyRound, route: "queues", availability: "coming-soon" };
const SERVICES = [secretsService, queue];

const item = (over: Partial<Schemas["AppServiceView"]> = {}): Schemas["AppServiceView"] => ({ kind: "secrets", name: "Secrets", provider: "platform", enabled_by: null, created_at: "2026-12-01T00:00:00Z", summary: { secrets: 18, scopes: 2 }, ...over });

describe("statesOf", () => {
  it("marks what the app enabled and summarizes it from the counters", () => {
    expect(statesOf([item()], SERVICES)).toEqual([
      { serviceId: "secrets", enabled: true, summary: "18 secrets · 2 scopes", counts: { secrets: 18, scopes: 2 } },
      { serviceId: "queues", enabled: false },
    ]);
  });

  it("ignores a kind the registry does not know", () => {
    expect(statesOf([item({ kind: "unknown" })], SERVICES).every((s) => !s.enabled)).toBe(true);
  });

  it("leaves the summary out when the caller got no counters", () => {
    expect(statesOf([item({ summary: undefined })], SERVICES)[0].summary).toBeUndefined();
  });
});

describe("secretsSummary", () => {
  it("handles singular, plural and empty", () => {
    expect(secretsSummary({ secrets: 1, scopes: 1 })).toBe("1 secret · 1 scope");
    expect(secretsSummary({ secrets: 3, scopes: 0 })).toBe("3 secrets · 0 scopes");
    expect(secretsSummary({ secrets: 0, scopes: 0 })).toBe("No secrets yet");
    expect(secretsSummary({})).toBeNull();
  });
});

describe("filterServices", () => {
  it("matches the name and the description, case-insensitively", () => {
    expect(filterServices(SERVICES, { query: "SECR", category: "" }).map((s) => s.id)).toEqual(["secrets"]);
    expect(filterServices(SERVICES, { query: "messages between", category: "" }).map((s) => s.id)).toEqual(["queues"]);
  });

  it("needs every word and the chosen category", () => {
    expect(filterServices(SERVICES, { query: "store nothing", category: "" })).toEqual([]);
    expect(filterServices(SERVICES, { query: "", category: "messaging" }).map((s) => s.id)).toEqual(["queues"]);
    expect(filterServices(SERVICES, { query: "secrets", category: "messaging" })).toEqual([]);
  });
});

describe("categories", () => {
  it("lists only the categories of registered services, in the catalog order", () => {
    expect(categoriesOf(SERVICES)).toEqual(["security", "messaging"]);
    expect(isCategory("security")).toBe(true);
    expect(isCategory("nope")).toBe(false);
  });
});

describe("splitServices", () => {
  it("puts enabled services first and the rest under available", () => {
    const states = statesOf([item()], SERVICES);
    const { enabled, available } = splitServices(SERVICES, states);

    expect(enabled.map((s) => s.id)).toEqual(["secrets"]);
    expect(available.map((s) => s.id)).toEqual(["queues"]);
  });
});

describe("serviceHref", () => {
  it("builds the service route under the app", () => {
    expect(serviceHref("/projects/p1/apps/a1", secretsService)).toBe("/projects/p1/apps/a1/services/secrets");
  });
});
