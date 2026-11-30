import * as Sentry from "@sentry/nextjs";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const apps = vi.hoisted(() => ({ view: vi.fn() }));
const session = vi.hoisted(() => ({ requireOrg: vi.fn() }));

vi.mock("react", async (original) => ({ ...(await original<typeof import("react")>()), cache: <T,>(fn: T) => fn }));
vi.mock("@/lib/session", () => session);
vi.mock("@/lib/projects", () => ({ preloadProject: vi.fn(), projectById: vi.fn(async () => ({ id: "p1", name: "owline", slug: "owline", permissions: {} })), appById: vi.fn(async () => ({ id: "a1", name: "front", registryId: "r1", lastSyncedAt: null, sourceHostId: null })) }));
vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), api: { apps } }));

import { loadApp } from "./load";

const signedIn = { session: { grants: {} }, org: { id: "o1", slug: "acme", name: "Acme" } };

beforeEach(() => {
  vi.clearAllMocks();
  session.requireOrg.mockResolvedValue(signedIn);
});

describe("loadApp", () => {
  it("asks for the app view once, before the session check answers", async () => {
    let signIn: (value: typeof signedIn) => void = () => {};
    session.requireOrg.mockReturnValue(new Promise((resolve) => { signIn = resolve; }));
    apps.view.mockRejectedValue(new ApiError(400, "refused"));
    const loaded = loadApp("p1", "a1");
    expect(apps.view).toHaveBeenCalledWith("p1", "a1");
    signIn(signedIn);
    await loaded;
    expect(apps.view).toHaveBeenCalledTimes(1);
  });

  it("reports an unexpected failure to Sentry", async () => {
    apps.view.mockRejectedValue(new ApiError(500, "Internal Server Error"));
    const loaded = await loadApp("p1", "a1");
    expect(loaded).toMatchObject({ ok: false, reason: "Internal Server Error" });
    expect(Sentry.captureException).toHaveBeenCalled();
  });

  it("does not report a refusal the API explained", async () => {
    apps.view.mockRejectedValue(new ApiError(400, "app r1 is not registered"));
    const loaded = await loadApp("p1", "a1");
    expect(loaded).toMatchObject({ ok: false, reason: "app r1 is not registered" });
    expect(Sentry.captureException).not.toHaveBeenCalled();
  });
});
