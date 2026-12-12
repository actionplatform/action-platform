import { describe, expect, it } from "vitest";
import type { Schemas } from "@/lib/api";
import { checkOf, connectionOf, requestOf, secretCards } from "./connections";

const connection = (over: Partial<Schemas["ConnectionView"]> = {}): Schemas["ConnectionView"] => ({
  id: "c1",
  plugin: "aws-ssm",
  name: "prod",
  account: "",
  region: "eu-west-1",
  role: "arn:aws:iam::123456789012:role/action-platform/ActionPlatformSecrets",
  options: { tier: "advanced" },
  is_default: false,
  state: "connected",
  detail: "ok",
  checked_at: "2026-12-01T10:00:00Z",
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:00:00Z",
  ...over,
});

const ssm = { slug: "aws-ssm", name: "AWS SSM Parameter Store", package: "action-platform" };

describe("secret connections", () => {
  it("picks the default connection of a backend first", () => {
    const rows = [connection({ id: "a" }), connection({ id: "b", is_default: true }), connection({ id: "c", plugin: "vault" })];

    expect(connectionOf(rows, "aws-ssm")?.id).toBe("b");
    expect(connectionOf(rows, "other")).toBeUndefined();
  });

  it("builds one card per backend with the aws-ssm options and the stored values", () => {
    const [card] = secretCards([ssm], [connection()]);

    expect(card.options.map((o) => o.key)).toEqual(["name", "role", "region", "advanced", "default"]);
    expect(card.values).toMatchObject({ name: "prod", region: "eu-west-1", advanced: true, default: false });
    expect(card.check).toMatchObject({ status: "connected", checked_at: "2026-12-01T10:00:00Z" });
    expect(card.checks).toBe(true);
  });

  it("an unchecked or missing connection has no check yet", () => {
    expect(secretCards([ssm], [])[0].check).toBeNull();
    expect(secretCards([ssm], [connection({ checked_at: null })])[0].check).toBeNull();
  });

  it("maps the advanced toggle to the tier option", () => {
    expect(requestOf("aws-ssm", { name: " prod ", role: "arn", advanced: true, default: true })).toEqual({
      plugin: "aws-ssm",
      name: "prod",
      account: "",
      region: "",
      role: "arn",
      options: { tier: "advanced" },
      default: true,
    });
    expect(requestOf("aws-ssm", { name: "prod" }).options).toEqual({ tier: "standard" });
    expect(requestOf("vault", { name: "prod" }).options).toEqual({});
  });

  it("keeps every step of a connection check", () => {
    const steps = [
      { step: "assume role", ok: true },
      { step: "write", ok: true },
      { step: "read", ok: false },
    ];

    expect(checkOf({ status: "error", detail: "read back a different value", steps, connection: connection() })).toEqual({
      status: "error",
      detail: "read back a different value",
      facts: {},
      checked_at: "2026-12-01T10:00:00Z",
      steps,
    });
  });
});
