import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./api";

const api = vi.hoisted(() => ({ signIn: vi.fn() }));

vi.mock("./auth-api", async (original) => ({
  ...(await original<typeof import("./auth-api")>()),
  authApi: api,
}));

vi.mock("./auth", () => ({
  requestClient: async () => ({ ip: "203.0.113.7", userAgent: "vitest" }),
  setSessionCookie: vi.fn(),
  clearSessionCookie: vi.fn(),
  sessionCookie: vi.fn(),
}));

import { signIn } from "./auth-actions";

const session = { cookie: "c", expires_at: "2030-01-01T00:00:00" };

beforeEach(() => vi.clearAllMocks());

describe("signIn", () => {
  it("says when the password has to be changed first", async () => {
    api.signIn.mockResolvedValue({ user: { must_change_password: true }, session });
    expect(await signIn("bob@example.com", "chosen-by-ana")).toEqual({ ok: true, data: { mustChangePassword: true } });

    api.signIn.mockResolvedValue({ user: {}, session });
    expect(await signIn("ana@example.com", "password1")).toEqual({ ok: true, data: { mustChangePassword: false } });
  });

  it("names an account lockout apart from the address limit", async () => {
    api.signIn.mockRejectedValueOnce(new ApiError(429, "too many wrong passwords for this account, try again in 15 minutes", "account_locked"));
    expect(await signIn("ana@example.com", "nope")).toEqual({ ok: false, error: "too many wrong passwords for this account, try again in 15 minutes" });

    api.signIn.mockRejectedValueOnce(new ApiError(429, "too many attempts, wait a minute"));
    expect(await signIn("ana@example.com", "nope")).toEqual({ ok: false, error: "too many attempts, wait a minute" });
  });
});
