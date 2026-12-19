import { describe, expect, it } from "vitest";
import type { Schemas } from "@/lib/api";
import { expiryOf, networksOf, runtimeEnv, scopeTone, SECRET_NAME, tokenState } from "./catalog";

const token = (over: Partial<Schemas["RuntimeTokenView"]> = {}): Schemas["RuntimeTokenView"] => ({
  id: "t1",
  name: "local",
  scope: "dev",
  prefix: "apsr_ab",
  created_by: null,
  created_at: "2026-12-01T00:00:00Z",
  last_used_at: null,
  last_address: null,
  expires_at: null,
  allowed_cidrs: [],
  revoked_at: null,
  ...over,
});

describe("secrets catalog helpers", () => {
  it("a token is revoked, expired or active", () => {
    const now = Date.parse("2026-12-10T00:00:00Z");

    expect(tokenState(token(), now)).toBe("active");
    expect(tokenState(token({ expires_at: "2026-12-09T00:00:00Z" }), now)).toBe("expired");
    expect(tokenState(token({ expires_at: "2026-12-11T00:00:00Z" }), now)).toBe("active");
    expect(tokenState(token({ revoked_at: "2026-12-02T00:00:00Z", expires_at: "2026-12-09T00:00:00Z" }), now)).toBe("revoked");
  });

  it("maps a scope state to a badge tone", () => {
    expect(scopeTone("applied")).toBe("success");
    expect(scopeTone("failed")).toBe("danger");
    expect(scopeTone("pending")).toBe("warning");
    expect(scopeTone("other")).toBe("neutral");
  });

  it("reads networks one per line or comma separated, without repeats", () => {
    expect(networksOf("10.0.0.0/8\n 192.168.1.0/24, 10.0.0.0/8 \n")).toEqual(["10.0.0.0/8", "192.168.1.0/24"]);
    expect(networksOf("  ")).toEqual([]);
  });

  it("an expiry is a positive whole number of days or none", () => {
    expect(expiryOf("30")).toBe(30);
    expect(expiryOf("")).toBeNull();
    expect(expiryOf("0")).toBeNull();
    expect(expiryOf("1.5")).toBeNull();
  });

  it("checks secret names and writes the runtime environment", () => {
    expect(SECRET_NAME.test("DATABASE_URL")).toBe(true);
    expect(SECRET_NAME.test("1BAD")).toBe(false);
    expect(runtimeEnv("apsr_x", "https://platform.example.com")).toBe("AP_RUNTIME_TOKEN=apsr_x\nAP_API_URL=https://platform.example.com");
  });
});
