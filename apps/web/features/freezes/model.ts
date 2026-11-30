import type { CalendarBand, CalendarDay, FreezeRow } from "@/lib/v1";

export const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;
export const CRITICALITIES = ["test", "low", "medium", "high", "critical"] as const;
export type Criticality = (typeof CRITICALITIES)[number];

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const SHORT_MONTHS = MONTHS.map((m) => m.slice(0, 3));
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

const APP_COLORS = ["bg-status-run", "bg-status-warn", "bg-status-ok", "bg-foreground", "bg-secondary", "bg-muted-foreground"];

export function appColor(index: number): string {
  return APP_COLORS[((index % APP_COLORS.length) + APP_COLORS.length) % APP_COLORS.length];
}

function parts(iso: string): { year: number; month: number; day: number; hour: number; minute: number } {
  const [d, t = "00:00"] = iso.split("T");
  const [year, month, day] = d.split("-").map(Number);
  const [hour, minute] = t.split(":").map(Number);
  return { year, month, day, hour, minute };
}

function weekdayOf(year: number, month: number, day: number): number {
  return (new Date(Date.UTC(year, month - 1, day)).getUTCDay() + 6) % 7;
}

export function monthLabel(month: string): string {
  const { year, month: m } = parts(`${month}-01`);
  return `${MONTHS[m - 1]} ${year}`;
}

export function shiftMonth(month: string, by: number): string {
  const { year, month: m } = parts(`${month}-01`);
  const total = year * 12 + (m - 1) + by;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, "0")}`;
}

export function dayTitle(date: string): string {
  const { year, month, day } = parts(date);
  return `${DAYS[weekdayOf(year, month, day)]}, ${day} ${MONTHS[month - 1]}`;
}

export function dayNumber(date: string): number {
  return parts(date).day;
}

export function bandLabel(band: Pick<CalendarBand, "starts" | "ends">): string {
  if (band.starts && band.ends) return `${band.starts}–${band.ends}`;
  if (band.starts) return `from ${band.starts}`;
  if (band.ends) return `until ${band.ends}`;
  return "all day";
}

function hm(p: { hour: number; minute: number }): string {
  return `${String(p.hour).padStart(2, "0")}:${String(p.minute).padStart(2, "0")}`;
}

function stamp(iso: string, weekdayOnly: boolean): string {
  const p = parts(iso);
  const weekday = WEEKDAYS[weekdayOf(p.year, p.month, p.day)];
  return weekdayOnly ? `${weekday} ${hm(p)}` : `${weekday} ${p.day} ${SHORT_MONTHS[p.month - 1]} ${hm(p)}`;
}

export function freezeWhen(freeze: Pick<FreezeRow, "starts_at" | "ends_at" | "repeat">): string {
  const weekly = freeze.repeat === "weekly";
  return `${weekly ? "Every " : ""}${stamp(freeze.starts_at, weekly)} → ${stamp(freeze.ends_at, weekly)}`;
}

export function freezeReach(freeze: Pick<FreezeRow, "criticalities" | "app_ids" | "project_id">, names: { apps: Record<string, string>; projects: Record<string, string> }): string {
  const where = freeze.project_id ? names.projects[freeze.project_id] ?? "one project" : "every project";
  const apps = freeze.app_ids.length ? freeze.app_ids.map((a) => names.apps[a] ?? a).join(", ") : "every app";
  const order = CRITICALITIES.filter((c) => freeze.criticalities.includes(c));
  return `${order.join(", ")} scopes · ${apps} · ${where}`;
}

export function dayDeploys(day: CalendarDay): number {
  return day.deploys.reduce((n, d) => n + d.count, 0);
}

export function heldText(day: CalendarDay): string {
  return `${day.held} of ${dayDeploys(day)} production deploy${dayDeploys(day) === 1 ? "" : "s"} on this day ran inside a freeze that is on now. Each would have been refused, or held for approval as a hotfix.`;
}

export function barWidth(count: number, max: number): string {
  return `${Math.max(12, Math.round((count / Math.max(1, max)) * 100))}%`;
}

export type FreezeDraft = { name: string; startsAt: string; endsAt: string; repeat: "none" | "weekly"; criticalities: Criticality[]; appIds: string[]; projectId: string };

export function draftProblem(draft: FreezeDraft): string | null {
  if (!draft.name.trim()) return "Name the freeze.";
  if (!draft.startsAt || !draft.endsAt) return "Pick when it starts and ends.";
  if (draft.endsAt <= draft.startsAt) return "It has to end after it starts.";
  if (draft.repeat === "weekly") {
    const start = Date.parse(`${draft.startsAt}:00Z`);
    const end = Date.parse(`${draft.endsAt}:00Z`);
    if (end - start > 7 * 86400000) return "A weekly freeze lasts at most seven days.";
  }
  if (!draft.criticalities.length) return "Hold at least one scope criticality.";
  return null;
}

export const ALL_APPS = "";

export function appFilter(value: string): string | null {
  return value === ALL_APPS ? null : value;
}
