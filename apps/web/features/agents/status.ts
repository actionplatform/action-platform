export const ACTIVE = new Set(["running", "waiting"]);

export const STATUS_TONE: Record<string, "success" | "danger" | "neutral" | "warning" | "info"> = {
  running: "info",
  waiting: "warning",
  done: "success",
  cancelled: "neutral",
  failed: "danger",
  passed: "success",
  success: "success",
  failure: "danger",
};
