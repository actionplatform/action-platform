import { headers } from "next/headers";
import type { PluginCardData } from "@/features/plugins";
import { publicOrigin } from "@/lib/origin";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export type PluginGroup = "ci" | "deploy" | "observability" | "notifications" | "access" | "other";

const GROUPS: [PluginGroup, RegExp][] = [
  ["deploy", /lambda|amplify|cloud-run|dokploy|kubernetes|fly|vercel|render/],
  ["observability", /sentry|datadog|grafana|prometheus|loki|tempo|pyroscope|newrelic|honeycomb|betterstack|uptime/],
  ["notifications", /notify|slack|discord|teams|mail/],
  ["ci", /jenkins|circleci|buildkite|drone/],
  ["access", /access|github/],
];

export function groupOf(slug: string): PluginGroup {
  return GROUPS.find(([, pattern]) => pattern.test(slug))?.[0] ?? "other";
}

function filled(text: string, issuer: string, organization: string, encode: (v: string) => string = encodeURIComponent): string {
  return text.replaceAll("{issuer}", encode(issuer)).replaceAll("{organization}", encode(organization));
}

export function filledOptions<T extends { action_url?: string; action_copy?: string }>(options: T[], issuer: string, organization: string): T[] {
  return options.map((o) => ({
    ...o,
    action_url: o.action_url ? filled(o.action_url, issuer, organization) : "",
    action_copy: o.action_copy ? filled(o.action_copy, issuer, organization, (v) => v) : "",
  }));
}

export async function pluginCards(groups?: PluginGroup[]): Promise<{ plugins: PluginCardData[]; canManage: boolean; organization: string; issuerHost: string }> {
  const { session, org } = await requireOrg();
  const canManage = !!session.grants["connect.manage"];
  const issuer = publicOrigin(await headers());
  const catalog = await v1.plugins().catch(() => ({ plugins: [] }));
  const checks = new Map((await v1.connectionChecks().catch(() => [])).map((c) => [c.plugin, { status: c.status ?? null, detail: c.detail ?? "", facts: c.facts ?? {}, checked_at: c.checked_at ?? null }]));
  const wanted = catalog.plugins.filter((p) => !groups || groups.includes(groupOf(p.slug)));
  const plugins = await Promise.all(
    wanted.map(async (p) => {
      const options = filledOptions(p.options ?? [], issuer, org.slug);
      const stored = canManage && options.length > 0 ? await v1.pluginOptions(p.slug).catch(() => ({ options: {}, secrets: [] })) : { options: {}, secrets: [] };
      return { slug: p.slug, name: p.name || p.slug, version: p.version, description: p.description, error: p.error ?? null, options, values: stored.options as Record<string, unknown>, secrets: stored.secrets ?? [], checks: p.checks ?? false, check: checks.get(p.slug) ?? null, latest: p.latest ?? "", update_available: p.update_available ?? false };
    }),
  );
  return { plugins, canManage, organization: org.slug, issuerHost: new URL(issuer).host };
}
