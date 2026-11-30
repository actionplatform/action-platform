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

  it("sends a user who has to change the password to the change-password page", async () => {
    sessionFromCookie.mockResolvedValue({ ...identity, user: { name: "a", must_change_password: true } });
    const { requireSession } = await import("./session");
    await expect(requireSession()).rejects.toThrow("/change-password");
  });

  it("sends a signed-in user who has to change the password there too", async () => {
    sessionFromCookie.mockResolvedValue({ ...identity, user: { name: "a", must_change_password: true } });
    const { requireSignedIn, getSession } = await import("./session");
    await expect(requireSignedIn()).rejects.toThrow("/change-password");
    expect(await getSession()).toMatchObject({ user: { must_change_password: true } });
  });

  it("lets a settled user through", async () => {
    const { requireSignedIn } = await import("./session");
    expect(await requireSignedIn()).toBe(identity);
  });

  it("makes one setup and one session call per render", async () => {
    const { requireOrg, requireSession, getSession } = await import("./session");
    await Promise.all([requireOrg(), requireSession(), getSession(), requireOrg()]);
    expect(setupStatus).toHaveBeenCalledTimes(1);
    expect(sessionFromCookie).toHaveBeenCalledTimes(1);
  });
});
