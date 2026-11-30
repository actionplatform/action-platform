import { beforeEach, describe, expect, it, vi } from "vitest";

const sessionFromCookie = vi.fn();
const setupStatus = vi.fn();

vi.mock("react", async (orig) => {
  const actual = await orig<typeof import("react")>();
  return { ...actual, cache: <F extends (...a: never[]) => unknown>(fn: F) => {
    let hit: ReturnType<F> | undefined;
    return ((...a: Parameters<F>) => (hit ??= fn(...a) as ReturnType<F>)) as F;
  } };
});
vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
vi.mock("next/navigation", () => ({ redirect: (to: string) => { throw new Error(to); } }));
vi.mock("./auth", () => ({ sessionCookie: async () => "cookie", sessionFromCookie }));
vi.mock("./setup", () => ({ setupStatus }));

const identity = { user: { name: "a" }, organization: { id: "o", name: "Org", slug: "org" }, organizations: [], role: "owner", grants: {} };

describe("session", () => {
  beforeEach(() => {
    vi.resetModules();
    sessionFromCookie.mockReset().mockResolvedValue(identity);
    setupStatus.mockReset().mockResolvedValue({ complete: true });
  });

  it("makes one setup and one session call per render", async () => {
    const { requireOrg, requireSession, getSession } = await import("./session");
    await Promise.all([requireOrg(), requireSession(), getSession(), requireOrg()]);
    expect(setupStatus).toHaveBeenCalledTimes(1);
    expect(sessionFromCookie).toHaveBeenCalledTimes(1);
  });
});
