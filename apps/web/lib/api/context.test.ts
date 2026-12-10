import { beforeEach, describe, expect, it, vi } from "vitest";

const client = vi.hoisted(() => ({ GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn(), DELETE: vi.fn() }));

vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), client }));

import { context } from "./context";

const ok = (data: unknown) => ({ data, response: { ok: true } });

beforeEach(() => {
  vi.clearAllMocks();
  for (const m of Object.values(client)) m.mockResolvedValue(ok({}));
});

describe("context client", () => {
  it("lists a project's entries with the filters", async () => {
    await context.contextEntries("p1", null, { q: "db", tag: "ops" });

    expect(client.GET).toHaveBeenCalledWith("/api/v1/projects/{project_id}/context", { params: { path: { project_id: "p1" }, query: { q: "db", tag: "ops" } } });
  });

  it("lists an app's entries and leaves empty filters out", async () => {
    await context.contextEntries("p1", "a1", { q: "", tag: "" });

    expect(client.GET).toHaveBeenCalledWith("/api/v1/projects/{project_id}/apps/{app_id}/context", { params: { path: { project_id: "p1", app_id: "a1" }, query: {} } });
  });

  it("creates on the project or on the app", async () => {
    const body = { title: "T", body: "b", tags: [] };

    await context.createContextEntry("p1", null, body);
    await context.createContextEntry("p1", "a1", body);

    expect(client.POST).toHaveBeenNthCalledWith(1, "/api/v1/projects/{project_id}/context", { params: { path: { project_id: "p1" } }, body });
    expect(client.POST).toHaveBeenNthCalledWith(2, "/api/v1/projects/{project_id}/apps/{app_id}/context", { params: { path: { project_id: "p1", app_id: "a1" } }, body });
  });

  it("patches and deletes by entry id", async () => {
    await context.changeContextEntry("p1", "a1", "e1", { title: "N" });
    await context.deleteContextEntry("p1", null, "e1");

    expect(client.PATCH).toHaveBeenCalledWith("/api/v1/projects/{project_id}/apps/{app_id}/context/{entry_id}", { params: { path: { project_id: "p1", app_id: "a1", entry_id: "e1" } }, body: { title: "N" } });
    expect(client.DELETE).toHaveBeenCalledWith("/api/v1/projects/{project_id}/context/{entry_id}", { params: { path: { project_id: "p1", entry_id: "e1" } } });
  });
});
