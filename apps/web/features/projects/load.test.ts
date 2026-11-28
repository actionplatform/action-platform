import * as Sentry from "@sentry/nextjs";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const apps = vi.hoisted(() => ({ get: vi.fn(), gitflow: vi.fn(), commits: vi.fn(), branches: vi.fn(), tags: vi.fn(), releases: vi.fn(), manifest: vi.fn(), changes: vi.fn() }));

vi.mock("react", async (original) => ({ ...(await original<typeof import("react")>()), cache: <T,>(fn: T) => fn }));
vi.mock("@/lib/session", () => ({ requireOrg: vi.fn(async () => ({ session: { grants: {} }, org: { id: "o1", slug: "acme", name: "Acme" } })) }));
vi.mock("@/lib/projects", () => ({ projectById: vi.fn(async () => ({ id: "p1", name: "owline", slug: "owline" })), appById: vi.fn(async () => ({ id: "a1", name: "front", registryId: "r1", lastSyncedAt: null, sourceHostId: null })) }));
vi.mock("@/lib/source-hosts", () => ({ hostsOf: vi.fn(async () => []) }));
vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), api: { apps, gitflowRules: vi.fn(async () => ({ kinds: [], protected: [] })) } }));

import { loadApp } from "./load";

beforeEach(() => {
  vi.clearAllMocks();
  for (const fn of Object.values(apps)) fn.mockResolvedValue({});
});

describe("loadApp", () => {
  it("reports an unexpected failure to Sentry", async () => {
    apps.get.mockRejectedValue(new ApiError(500, "Internal Server Error"));
    const loaded = await loadApp("p1", "a1");
    expect(loaded).toMatchObject({ ok: false, reason: "Internal Server Error" });
    expect(Sentry.captureException).toHaveBeenCalled();
  });

  it("does not report a refusal the API explained", async () => {
    apps.get.mockRejectedValue(new ApiError(400, "app r1 is not registered"));
    const loaded = await loadApp("p1", "a1");
    expect(loaded).toMatchObject({ ok: false, reason: "app r1 is not registered" });
    expect(Sentry.captureException).not.toHaveBeenCalled();
  });
});
