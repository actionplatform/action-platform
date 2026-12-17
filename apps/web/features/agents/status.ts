export const ACTIVE = new Set(["running", "waiting"]);

export type Tone = "success" | "danger" | "neutral" | "warning" | "info";

export const STATUS_TONE: Record<string, Tone> = {
  running: "info",
  waiting: "warning",
  done: "success",
  cancelled: "neutral",
  failed: "danger",
  passed: "success",
  success: "success",
  failure: "danger",
};

export const DOT_TONE: Record<Tone, string> = {
  success: "bg-status-ok",
  danger: "bg-status-bad",
  warning: "bg-status-warn",
  info: "bg-status-run",
  neutral: "bg-muted-foreground",
};

export function toneOf(status: string | null | undefined): Tone {
  return (status && STATUS_TONE[status]) || "neutral";
}

export function statusLabel(status: string): string {
  const text = status.replace(/_/g, " ");

  return text.charAt(0).toUpperCase() + text.slice(1);
}
