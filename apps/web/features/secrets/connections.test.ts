import { describe, expect, it } from "vitest";
import type { Schemas } from "@/lib/api";
import { changeOf, checkOf, connectionOf, optionsOf, requestOf, secretCards } from "./connections";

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

const account = {
  key: "account",
  label: "AWS account ID",
  kind: "text",
  help: "Paste the account ID the command prints.",
  required: true,
  action_label: "Connect AWS",
  action_url: "https://console.aws.amazon.com/cloudshell/home?region=us-east-1",
  action_copy: "aws cloudformation deploy --stack-name action-platform-secrets",
  default: "",
};

const ssm = { slug: "aws-ssm", name: "AWS SSM Parameter Store", package: "action-platform", options: [account] };
const vault = { slug: "vault", name: "Vault", package: "apx-vault", options: [] };

describe("secret connections", () => {
  it("picks the default connection of a backend first", () => {
    const rows = [connection({ id: "a" }), connection({ id: "b", is_default: true }), connection({ id: "c", plugin: "vault" })];

    expect(connectionOf(rows, "aws-ssm")?.id).toBe("b");
    expect(connectionOf(rows, "other")).toBeUndefined();
  });

  it("draws the form the backend declares: aws-ssm asks only for the account ID", () => {
    const [card] = secretCards([ssm], [connection({ account: "123456789012" })]);

    expect(card.options.map((o) => o.key)).toEqual(["account"]);
    expect(card.options[0]).toMatchObject({ action_label: "Connect AWS", required: true });
    expect(card.values).toMatchObject({ account: "123456789012", tier: "advanced", default: false });
    expect(card.check).toMatchObject({ status: "connected", checked_at: "2026-12-01T10:00:00Z" });
    expect(card.checks).toBe(true);
  });

  it("falls back to the generic form for a backend that declares none", () => {
    expect(optionsOf(vault).map((o) => o.key)).toEqual(["name", "account", "region", "role", "default"]);
  });

  it("an unchecked or missing connection has no check yet", () => {
    expect(secretCards([ssm], [])[0].check).toBeNull();
    expect(secretCards([ssm], [connection({ checked_at: null })])[0].check).toBeNull();
  });

  it("creates an aws-ssm connection from the account ID alone", () => {
    expect(requestOf(ssm.options, "aws-ssm", { account: " 123456789012 " })).toEqual({
      plugin: "aws-ssm",
      name: "",
      account: "123456789012",
      region: "",
      role: "",
      options: {},
      default: false,
    });
  });

  it("changes only what the form declares and lets the account name the role", () => {
    const request = requestOf(ssm.options, "aws-ssm", { account: "123456789012" });

    expect(changeOf(ssm.options, request)).toEqual({ account: "123456789012", role: "" });
  });

  it("keeps a backend's own options and the generic fields", () => {
    const options = [...optionsOf(vault), { key: "mount", label: "Mount", kind: "text", help: "", required: false }];
    const request = requestOf(options, "vault", { name: " prod ", role: "r", mount: " kv ", default: true });

    expect(request).toMatchObject({ name: "prod", role: "r", options: { mount: "kv" }, default: true });
    expect(changeOf(options, request)).toEqual({ name: "prod", account: "", region: "", role: "r", options: { mount: "kv" } });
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
