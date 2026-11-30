import { describe, expect, it } from "vitest";
import { filterApps, searchQuery } from "./filter";

const apps = [
  { name: "Billing-API", url: "https://github.com/acme/billing" },
  { name: "web", url: "https://github.com/acme/storefront" },
  { name: "worker", url: null },
];
const fields = (a: (typeof apps)[number]) => [a.name, a.url];

describe("filterApps", () => {
  it("returns every item for an empty or blank query", () => {
    expect(filterApps(apps, "", fields)).toEqual(apps);
    expect(filterApps(apps, "   ", fields)).toEqual(apps);
  });

  it("matches a case-insensitive substring of the name", () => {
    expect(filterApps(apps, "billing", fields).map((a) => a.name)).toEqual(["Billing-API"]);
    expect(filterApps(apps, "WOR", fields).map((a) => a.name)).toEqual(["worker"]);
  });

  it("matches the repository too", () => {
    expect(filterApps(apps, "storefront", fields).map((a) => a.name)).toEqual(["web"]);
  });

  it("returns nothing when no field matches", () => {
    expect(filterApps(apps, "zzz", fields)).toEqual([]);
  });
});

describe("searchQuery", () => {
  it("reads and trims q", () => {
    expect(searchQuery({ q: "  api " })).toBe("api");
    expect(searchQuery({ q: ["web", "x"] })).toBe("web");
    expect(searchQuery({})).toBe("");
  });
});
