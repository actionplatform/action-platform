import { describe, expect, it } from "vitest";
import { APP_REDIRECTS, CONNECT_REDIRECTS } from "./app-routes";

function redirect(path: string): string | null {
  for (const { source, destination, has } of APP_REDIRECTS) {
    if (has) continue;

    const names: string[] = [];
    const pattern = source.replace(/:(\w+)(\+)?/g, (_, name: string, plus?: string) => { names.push(name); return plus ? "(.+)" : "([^/]+)"; });
    const match = new RegExp(`^${pattern}$`).exec(path);
    if (!match) continue;
    return names.reduce((out, name, i) => out.replace(new RegExp(`:${name}\\+?`), match[i + 1]), destination);
  }
  return null;
}

describe("app redirects", () => {
  it("send the old app tabs to their new homes", () => {
    expect(redirect("/projects/p1/apps/a1/settings/ci")).toBe("/projects/p1/apps/a1/settings?tab=ci");
    expect(redirect("/projects/p1/apps/a1/ci")).toBe("/projects/p1/apps/a1/pipelines");
    expect(redirect("/projects/p1/apps/a1/ci/connect")).toBe("/projects/p1/apps/a1/settings?tab=ci");
    expect(redirect("/projects/p1/apps/a1/settings/configuration")).toBe("/projects/p1/apps/a1/settings?tab=deploy");
    expect(redirect("/projects/p1/apps/a1/settings/scopes")).toBe("/projects/p1/apps/a1/scopes");
    expect(redirect("/projects/p1/apps/a1/settings/scopes/new")).toBe("/projects/p1/apps/a1/scopes/new");
    expect(redirect("/projects/p1/apps/a1/settings/scopes/prod")).toBe("/projects/p1/apps/a1/scopes/prod");
    expect(redirect("/projects/p1/apps/a1/configuration")).toBe("/projects/p1/apps/a1/settings?tab=deploy");
    expect(redirect("/projects/p1/apps/a1/activity")).toBe("/projects/p1/apps/a1");
    expect(redirect("/projects/p1/apps/a1/activity/new")).toBe("/projects/p1/apps/a1/pull-requests/new");
  });

  it("send the old Services tabs to their own pages", () => {
    const to = (value: string) => APP_REDIRECTS.find((r) => r.has?.some((h) => h.key === "tab" && h.value === value))?.destination;

    expect(to("secrets")).toBe("/projects/:project/apps/:app/services/secrets");
    expect(to("tokens")).toBe("/projects/:project/apps/:app/services/secrets/runtime-tokens");
    expect(to("log")).toBe("/projects/:project/apps/:app/services/secrets/access-log");
    expect(APP_REDIRECTS.filter((r) => r.source.endsWith("/services")).every((r) => r.has?.length === 1 && r.permanent)).toBe(true);
  });

  it("leave the tabs that stay where they are", () => {
    for (const tab of ["", "/releases", "/scopes", "/scopes/new", "/deployments", "/settings", "/pull-requests/new", "/services", "/services/secrets"]) {
      expect(redirect(`/projects/p1/apps/a1${tab}`)).toBeNull();
    }
  });
});

describe("connect redirects", () => {
  it("sends the old Deploy page to Cloud permanently", () => {
    expect(CONNECT_REDIRECTS).toContainEqual({ source: "/connect/deploy", destination: "/connect/cloud", permanent: true });
  });

  it("sends the removed Admin and Plugins pages to Connect", () => {
    expect(CONNECT_REDIRECTS).toContainEqual({ source: "/admin", destination: "/connect/git", permanent: true });
    expect(CONNECT_REDIRECTS).toContainEqual({ source: "/plugins", destination: "/connect/git", permanent: true });
  });

  it("keeps the old Admin instance tab on Settings, ahead of the Admin catch-all", () => {
    const instance = CONNECT_REDIRECTS.findIndex((r) => r.source === "/admin" && r.has?.some((h) => h.key === "tab" && h.value === "instance"));
    expect(CONNECT_REDIRECTS[instance]?.destination).toBe("/settings?tab=status");
    expect(instance).toBeLessThan(CONNECT_REDIRECTS.findIndex((r) => r.source === "/admin" && !r.has));
  });
});
