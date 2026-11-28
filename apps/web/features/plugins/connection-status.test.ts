import { describe, expect, it } from "vitest";
import { checkState, filled, insecureUrl, trustCondition } from "./connection-status";

describe("checkState", () => {
  const now = Date.parse("2026-11-28T12:00:00Z");

  it("names each status", () => {
    expect(checkState(null).label).toBe("Not tested yet");
    expect(checkState({ status: "connected", detail: "", facts: {}, checked_at: "2026-11-28T10:00:00" }, now)).toEqual({ label: "Connected · checked 2 hours ago", tone: "ok" });
    expect(checkState({ status: "unauthorized", detail: "", facts: {}, checked_at: null }).tone).toBe("bad");
    expect(checkState({ status: "error", detail: "", facts: {}, checked_at: null }).label).toBe("Error");
    expect(checkState({ status: "not_configured", detail: "", facts: {}, checked_at: null }).label).toBe("Not configured");
  });
});

describe("trustCondition", () => {
  it("is the exact pair of values the role's trust policy needs for the organization", () => {
    expect(JSON.parse(trustCondition("acme", "cloud.actionplatform.io"))).toEqual({
      "cloud.actionplatform.io:sub": "org:acme:*",
      "aws:RequestTag/action-platform:prefix": "ap-acme-*",
    });
  });
});

describe("insecureUrl", () => {
  it("flags plain http and a bare IP with a port", () => {
    expect(insecureUrl("http://dokploy.acme.dev")).toMatch(/Plain http/);
    expect(insecureUrl("http://177.7.40.226:3000")).toMatch(/Plain http/);
    expect(insecureUrl("https://177.7.40.226:3000")).toMatch(/IP address/);
  });

  it("lets an https domain, an https IP without a port and an empty field through", () => {
    expect(insecureUrl("https://dokploy.acme.dev")).toBeNull();
    expect(insecureUrl("dokploy.acme.dev:3000")).toBeNull();
    expect(insecureUrl("https://177.7.40.226")).toBeNull();
    expect(insecureUrl("")).toBeNull();
    expect(insecureUrl("not a url ::")).toBeNull();
  });
});

describe("filled", () => {
  it("puts another option's value in a link, waits while it is empty", () => {
    expect(filled("{url}/dashboard/settings/profile", { url: " https://d.test/ " })).toBe("https://d.test/dashboard/settings/profile");
    expect(filled("{url}/x", { url: "" })).toBeNull();
    expect(filled("https://console.aws.amazon.com/", {})).toBe("https://console.aws.amazon.com/");
  });
});
