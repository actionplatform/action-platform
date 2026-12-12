import type { ConnectionCheck, PluginCardData, PluginOption } from "@/features/plugins";
import type { Schemas } from "@/lib/api";

type Connection = Schemas["ConnectionView"];
type Backend = Schemas["BackendView"];
type Test = Schemas["ConnectionTest"];

export type SecretCheck = ConnectionCheck;

const NAME: PluginOption = { key: "name", label: "Connection name", kind: "text", help: "How the organization calls this account.", required: true };
const DEFAULT: PluginOption = { key: "default", label: "Default", kind: "bool", help: "Every secret is written through the default connection.", required: false };

const SSM: PluginOption[] = [
  NAME,
  { key: "role", label: "Role ARN", kind: "text", help: "The ActionPlatformSecrets role of the connect stack; the platform assumes it.", required: true, default: "arn:aws:iam::123456789012:role/action-platform/ActionPlatformSecrets" },
  { key: "region", label: "Region", kind: "text", help: "Where the parameters live.", required: false, default: "us-east-1" },
  { key: "advanced", label: "Advanced tier", kind: "bool", help: "Parameters up to 8 KB instead of 4 KB; AWS charges for the Advanced tier.", required: false },
  DEFAULT,
];

const GENERIC: PluginOption[] = [
  NAME,
  { key: "account", label: "Account", kind: "text", help: "", required: false },
  { key: "region", label: "Region", kind: "text", help: "", required: false },
  { key: "role", label: "Role", kind: "text", help: "", required: false },
  DEFAULT,
];

export function optionsOf(slug: string): PluginOption[] {
  return slug === "aws-ssm" ? SSM : GENERIC;
}

export function connectionOf(connections: Connection[], slug: string): Connection | undefined {
  const own = connections.filter((c) => c.plugin === slug);

  return own.find((c) => c.is_default) ?? own[0];
}

function stateOf(connection: Connection): SecretCheck | null {
  if (!connection.checked_at) return null;

  return { status: connection.state, detail: connection.detail, facts: {}, checked_at: connection.checked_at };
}

export function valuesOf(connection: Connection | undefined): Record<string, unknown> {
  if (!connection) return {};

  return {
    name: connection.name,
    account: connection.account,
    region: connection.region,
    role: connection.role,
    advanced: connection.options.tier === "advanced",
    default: connection.is_default,
  };
}

export function secretCards(backends: Backend[], connections: Connection[]): PluginCardData[] {
  return backends.map((backend) => {
    const connection = connectionOf(connections, backend.slug);

    return {
      slug: backend.slug,
      name: backend.name || backend.slug,
      version: "",
      description: backend.package ? `Provided by ${backend.package}.` : "",
      error: null,
      options: optionsOf(backend.slug),
      values: valuesOf(connection),
      checks: true,
      check: connection ? stateOf(connection) : null,
    };
  });
}

function text(values: Record<string, unknown>, key: string): string {
  const value = values[key];

  return typeof value === "string" ? value.trim() : "";
}

export function requestOf(slug: string, values: Record<string, unknown>): Schemas["ConnectionRequest"] {
  const options: Record<string, string> = slug === "aws-ssm" ? { tier: values.advanced ? "advanced" : "standard" } : {};

  return {
    plugin: slug,
    name: text(values, "name"),
    account: text(values, "account"),
    region: text(values, "region"),
    role: text(values, "role"),
    options,
    default: !!values.default,
  };
}

export function checkOf(test: Test): SecretCheck {
  return {
    status: test.status,
    detail: test.detail,
    facts: {},
    checked_at: test.connection.checked_at ?? null,
    steps: test.steps,
  };
}
