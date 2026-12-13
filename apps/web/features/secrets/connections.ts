import type { ConnectionCheck, PluginCardData, PluginOption } from "@/features/plugins";
import type { Schemas } from "@/lib/api";

type Connection = Schemas["ConnectionView"];
type Backend = Schemas["BackendView"];
type Test = Schemas["ConnectionTest"];

export type SecretCheck = ConnectionCheck;

const NAME: PluginOption = { key: "name", label: "Connection name", kind: "text", help: "How the organization calls this account.", required: true };
const DEFAULT: PluginOption = { key: "default", label: "Default", kind: "bool", help: "Every secret is written through the default connection.", required: false };

const GENERIC: PluginOption[] = [
  NAME,
  { key: "account", label: "Account", kind: "text", help: "", required: false },
  { key: "region", label: "Region", kind: "text", help: "", required: false },
  { key: "role", label: "Role", kind: "text", help: "", required: false },
  DEFAULT,
];

const FIELDS = ["name", "account", "region", "role"] as const;

type Field = (typeof FIELDS)[number];

export function optionsOf(backend: Backend): PluginOption[] {
  const declared = (backend.options ?? []) as PluginOption[];

  return declared.length > 0 ? declared : GENERIC;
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
    ...connection.options,
    name: connection.name,
    account: connection.account,
    region: connection.region,
    role: connection.role,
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
      options: optionsOf(backend),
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

function isField(key: string): key is Field {
  return (FIELDS as readonly string[]).includes(key);
}

export function requestOf(options: PluginOption[], slug: string, values: Record<string, unknown>): Schemas["ConnectionRequest"] {
  const own: Record<string, string> = {};

  for (const o of options) {
    if (isField(o.key) || o.key === "default") continue;

    own[o.key] = o.kind === "bool" ? String(!!values[o.key]) : text(values, o.key);
  }

  return {
    plugin: slug,
    name: text(values, "name"),
    account: text(values, "account"),
    region: text(values, "region"),
    role: text(values, "role"),
    options: own,
    default: !!values.default,
  };
}

export function changeOf(options: PluginOption[], request: Schemas["ConnectionRequest"]): Schemas["ConnectionChange"] {
  const keys = new Set(options.map((o) => o.key));
  const change: Schemas["ConnectionChange"] = {};

  for (const field of FIELDS) {
    if (keys.has(field)) change[field] = request[field] ?? "";
  }

  if (keys.has("account") && !keys.has("role")) change.role = "";

  if (Object.keys(request.options).length > 0) change.options = request.options;

  return change;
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
