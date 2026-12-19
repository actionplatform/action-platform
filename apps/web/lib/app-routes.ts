export function appBase(projectId: string, appId: string): string {
  return `/projects/${projectId}/apps/${appId}`;
}

export function appPath(projectId: string, appId: string, tab: string): string {
  return tab ? `${appBase(projectId, appId)}/${tab}` : appBase(projectId, appId);
}

const APP = "/projects/:project/apps/:app";

type Redirect = { source: string; destination: string; permanent: boolean; has?: { type: "query"; key: string; value?: string }[] };

const SERVICES_TAB = (value: string, destination: string): Redirect => ({ source: `${APP}/services`, has: [{ type: "query", key: "tab", value }], destination, permanent: true });

export const APP_REDIRECTS: Redirect[] = [
  { source: `${APP}/settings/ci`, destination: `${APP}/settings?tab=ci`, permanent: true },
  { source: `${APP}/ci`, destination: `${APP}/pipelines`, permanent: true },
  { source: `${APP}/ci/connect`, destination: `${APP}/settings?tab=ci`, permanent: true },
  { source: `${APP}/settings/configuration`, destination: `${APP}/settings?tab=deploy`, permanent: true },
  { source: `${APP}/settings/scopes`, destination: `${APP}/scopes`, permanent: true },
  { source: `${APP}/settings/scopes/:path+`, destination: `${APP}/scopes/:path+`, permanent: true },
  { source: `${APP}/configuration`, destination: `${APP}/settings?tab=deploy`, permanent: true },
  { source: `${APP}/activity`, destination: APP, permanent: true },
  { source: `${APP}/activity/new`, destination: `${APP}/pull-requests/new`, permanent: true },
  SERVICES_TAB("secrets", `${APP}/services/secrets`),
  SERVICES_TAB("tokens", `${APP}/services/secrets/runtime-tokens`),
  SERVICES_TAB("log", `${APP}/services/secrets/access-log`),
];

export const CONNECT_REDIRECTS: Redirect[] = [
  { source: "/connect/deploy", destination: "/connect/cloud", permanent: true },
  { source: "/admin", has: [{ type: "query", key: "tab", value: "instance" }], destination: "/settings?tab=status", permanent: true },
  { source: "/admin", destination: "/connect/git", permanent: true },
  { source: "/plugins", destination: "/connect/git", permanent: true },
];
