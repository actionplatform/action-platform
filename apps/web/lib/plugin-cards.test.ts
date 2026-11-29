import { describe, expect, it, vi } from "vitest";

vi.mock("next/headers", () => ({ headers: vi.fn() }));
vi.mock("@/lib/session", () => ({ requireOrg: vi.fn() }));
vi.mock("@/lib/v1", () => ({ v1: {} }));

import { groupOf } from "./plugin-cards";

describe("groupOf", () => {
  it.each(["aws-lambda", "aws-amplify", "dokploy", "gcp-cloud-run"])("puts %s under deploy", (slug) => {
    expect(groupOf(slug)).toBe("deploy");
  });

  it("leaves unknown plugins under other", () => {
    expect(groupOf("example")).toBe("other");
  });
});
