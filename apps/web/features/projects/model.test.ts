import { describe, expect, it } from "vitest";
import type { AppDetail } from "@/lib/api";
import type { Grants } from "@/lib/permissions";
import { toView } from "./model";

const detail = (project: Partial<AppDetail["project"]>): AppDetail => ({ id: "r1", url: "https://github.com/acme/front.git", default_branch: "main", project: { name: "", ...project }, source_host: {}, deploy: {}, release: {}, services: {}, links: [], last_version: null, components: [], branch: "main", latest_tag: null, clean: true }) as AppDetail;

const input = (d: AppDetail) => ({ projectId: "p1", projectName: "owline", projectSlug: "owline", orgSlug: "acme", appId: "a1", appName: "front", detail: d, health: { branch: "main", problems: [], checked_commits: 0, ok: true, stable: null, behind: [], hooks: [] }, branches: [], tags: [], lastSyncedAt: null, manifest: "\n", manifestMirrored: false, changes: [], grants: {} as Grants, rules: { kinds: [], protected: ["main"] } });

describe("toView", () => {
  it("reads a repository without platform.toml as not installed", () => {
    const view = toView(input(detail({ type: null, language: null, ci: null })));
    expect(view.installed).toBe(false);
    expect(view.name).toBe("front");
    expect(view.labels).toEqual([]);
    expect(view.version).toBeNull();
  });

  it("reads a platform.toml without a type as installed", () => {
    const view = toView({ ...input(detail({ name: "front", type: null })), manifest: "name = \"front\"\n" });
    expect(view.installed).toBe(true);
    expect(view.type).toBeNull();
  });

  it("reads a manifest with a declared type as installed", () => {
    expect(toView({ ...input(detail({ name: "front", type: "web" })), manifest: "type = \"web\"\n" }).installed).toBe(true);
  });

  it("does not read a declared type alone as a manifest", () => {
    expect(toView(input(detail({ name: "front", type: "web" }))).installed).toBe(false);
  });
});
