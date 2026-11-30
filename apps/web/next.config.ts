import { withSentryConfig } from "@sentry/nextjs/config";
import type { NextConfig } from "next";
import { APP_REDIRECTS, CONNECT_REDIRECTS } from "./lib/app-routes";
import { readdirSync, readFileSync } from "node:fs";

const version = readFileSync(new URL("./LAST_VERSION", import.meta.url), "utf8").trim();
const features = readdirSync(new URL("./features", import.meta.url), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => `@/features/${d.name}`);


const config: NextConfig = {
  reactStrictMode: true,
  output: "standalone",
  env: { WEB_VERSION: version },
  experimental: { optimizePackageImports: features },
  async redirects() {
    return [
      { source: "/teams", destination: "/organization/teams", permanent: true },
      { source: "/teams/:team", destination: "/organization/teams/:team", permanent: true },
      { source: "/settings/members", destination: "/organization/members", permanent: true },
      { source: "/settings/people", destination: "/organization/members", permanent: true },
      { source: "/settings/people/teams", destination: "/organization/teams", permanent: true },
      { source: "/settings/people/teams/:team", destination: "/organization/teams/:team", permanent: true },
      { source: "/settings/access", destination: "/organization/access", permanent: true },
      { source: "/settings/instance", destination: "/settings?tab=status", permanent: true },
      { source: "/admin", has: [{ type: "query", key: "tab", value: "instance" }], destination: "/settings?tab=status", permanent: true },
      { source: "/settings/hosts", destination: "/connect/git", permanent: true },
      { source: "/settings/integrations", destination: "/connect/git", permanent: true },
      { source: "/integrations", destination: "/settings", permanent: true },
      { source: "/integrations/hosts", destination: "/settings", permanent: true },
      { source: "/integrations/cloud", destination: "/plugins", permanent: true },
      { source: "/settings/gitflow", destination: "/settings", permanent: true },
      { source: "/settings/api", destination: "/organization/sessions", permanent: true },
      { source: "/settings/developers", destination: "/organization/sessions", permanent: true },
      { source: "/account", destination: "/organization/sessions", permanent: false },
      ...CONNECT_REDIRECTS,
      ...APP_REDIRECTS,
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
        ],
      },
    ];
  },
};

export default withSentryConfig(config, {
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
  authToken: process.env.SENTRY_AUTH_TOKEN,
  silent: !process.env.CI,
  sourcemaps: { disable: !process.env.SENTRY_AUTH_TOKEN, deleteSourcemapsAfterUpload: true },
  telemetry: false,
  widenClientFileUpload: true,
  webpack: { treeshake: { removeDebugLogging: true } },
  release: { name: process.env.SENTRY_RELEASE ?? `web@${version}`, create: !!process.env.SENTRY_AUTH_TOKEN },
});
