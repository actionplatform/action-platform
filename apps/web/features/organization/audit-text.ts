import type { AuditEventRow } from "@/lib/v1";

type Seat = { name?: string; role?: string };
type Payload = {
  role?: string;
  teams?: Seat[];
  team?: Seat;
  before?: unknown;
  after?: unknown;
  approved?: boolean;
  outcome?: string;
  counts?: Record<string, number>;
  error?: string;
  email?: string;
  detail?: string;
  job?: string;
  imported_from?: string;
};

const COUNTED = ["projects", "apps", "teams", "members", "invitations", "login_invitations"] as const;
const COUNT_LABEL: Record<(typeof COUNTED)[number], string> = { projects: "projects", apps: "apps", teams: "teams", members: "members", invitations: "invitations", login_invitations: "login invitations" };

function payloadOf(e: AuditEventRow): Payload {
  return (e.payload ?? {}) as Payload;
}

function onOff(value: unknown): string {
  return value ? "on" : "off";
}

export function auditSentence(e: AuditEventRow): string {
  const who = e.actor ?? "Someone";
  const p = payloadOf(e);
  const team = p.team?.name ?? "a team";
  switch (e.kind) {
    case "invitation.created":
      return `${who} invited ${e.subject}${p.role ? ` as ${p.role}` : ""}`;
    case "invitation.accepted":
      return `${who} accepted the invitation for ${e.subject}`;
    case "invitation.cancelled":
      return `${who} cancelled the invitation for ${e.subject}`;
    case "organization.imported":
      return p.outcome === "failed" ? `${who}'s import of ${e.subject} failed` : `${who} imported ${e.subject}`;
    case "member.added":
      return `${who} added ${e.subject} to the organization${p.role ? ` as ${p.role}` : ""}`;
    case "member.role_changed":
      return `${who} changed ${e.subject}'s organization role: ${String(p.before)} → ${String(p.after)}`;
    case "member.removed":
      return `${who} removed ${e.subject} from the organization`;
    case "member.left":
      return `${e.subject} left the organization`;
    case "team.updated":
      return p.before && p.before !== p.after ? `${who} renamed the team ${String(p.before)} to ${e.subject}` : `${who} updated the team ${e.subject}`;
    case "team.deleted":
      return `${who} deleted the team ${e.subject}`;
    case "team.member_added":
      return `${who} added ${e.subject} to ${team} as ${String(p.after)}`;
    case "team.member_removed":
      return `${who} removed ${e.subject} from ${team}`;
    case "team.member_role_changed":
      return `${who} changed ${e.subject}'s role in ${team}: ${String(p.before)} → ${String(p.after)}`;
    case "protection.default_changed":
      return `${who} turned the default branch protection ${onOff(p.after)}`;
    case "approval.executed":
      return p.outcome === "failed" ? `${who}'s approved request ${e.subject} failed when it ran` : `${who}'s approved request ${e.subject} ran`;
    default:
      return `${who}: ${e.kind} ${e.subject}`;
  }
}

export function auditDetail(e: AuditEventRow): string {
  const p = payloadOf(e);
  if (e.kind === "organization.imported") {
    if (p.outcome === "failed") return p.error ?? "";
    const counts = p.counts ?? {};
    return COUNTED.filter((k) => counts[k]).map((k) => `${counts[k]} ${COUNT_LABEL[k]}`).join(" · ");
  }
  const imported = p.imported_from ? `imported from ${p.imported_from}` : null;
  const seats = p.teams?.length ? p.teams.map((t) => `${t.name} (${t.role})`).join(", ") : null;
  if (e.kind.startsWith("invitation.") && (seats || imported)) return [seats, imported].filter(Boolean).join(" · ");
  if (e.kind === "member.added") return [p.email, seats, imported].filter(Boolean).join(" · ");
  if (e.kind === "member.removed" || e.kind === "member.left" || e.kind === "member.role_changed") return [p.email, p.role].filter(Boolean).join(" · ");
  if (imported) return imported;
  if (e.kind === "approval.executed") return [p.detail, p.job ? `job ${p.job}` : null].filter(Boolean).join(" · ");
  if (p.approved) return "through an approved request";
  return "";
}

export function auditStatus(e: AuditEventRow): { label: string; tone: "success" | "danger" } | null {
  const p = payloadOf(e);
  if (p.approved) return { label: "approved", tone: "success" };
  if (e.kind === "approval.executed") return p.outcome === "failed" ? { label: "failed", tone: "danger" } : { label: "ran", tone: "success" };
  if (e.kind === "organization.imported") return p.outcome === "failed" ? { label: "failed", tone: "danger" } : { label: "done", tone: "success" };
  return null;
}
