import { relativeTime } from "@/lib/time";

export type ConnectionCheck = {
  status: string | null;
  detail: string;
  facts: Record<string, string>;
  checked_at: string | null;
  steps?: { step: string; ok: boolean }[];
};

export type Tone = "ok" | "bad" | "warn" | "neutral";

export function checkState(check: ConnectionCheck | null | undefined, now = Date.now()): { label: string; tone: Tone } {
  switch (check?.status) {
    case "connected":
      return { label: check.checked_at ? `Connected · checked ${relativeTime(check.checked_at, now)}` : "Connected", tone: "ok" };
    case "unauthorized":
      return { label: "Not authorized for this organization", tone: "bad" };
    case "error":
      return { label: "Error", tone: "bad" };
    case "not_configured":
      return { label: "Not configured", tone: "neutral" };
    default:
      return { label: "Not tested yet", tone: "neutral" };
  }
}

export function trustCondition(organization: string, host: string): string {
  return JSON.stringify(
    {
      [`${host}:sub`]: `org:${organization}:*`,
      "aws:RequestTag/action-platform:prefix": `ap-${organization}-*`,
    },
    null,
    2,
  );
}

export function insecureUrl(value: string): string | null {
  const text = value.trim();
  if (!text) return null;
  let url: URL;
  try {
    url = new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(text) ? text : `https://${text}`);
  } catch {
    return null;
  }
  if (url.protocol === "http:") return "Plain http sends the API key unencrypted. Use the https domain of the instance.";
  const bare = /^\d{1,3}(\.\d{1,3}){3}$/.test(url.hostname) || url.hostname.startsWith("[");
  if (bare && url.port) return "An IP address with a port has no certificate. Use the https domain of the instance.";
  return null;
}

export function filled(template: string, values: Record<string, unknown>): string | null {
  let missing = false;
  const text = template.replace(/\{([a-z_]+)\}/g, (_, key: string) => {
    const value = String(values[key] ?? "").trim().replace(/\/$/, "");
    if (!value) missing = true;
    return value;
  });
  return missing ? null : text;
}
