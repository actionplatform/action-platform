import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AuditEventRow } from "@/lib/v1";
import { AuditTable } from "./audit-table";
import { auditDetail, auditSentence } from "./audit-text";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), push: vi.fn() }), usePathname: () => "/dashboard/activity", useSearchParams: () => new URLSearchParams() }));

afterEach(cleanup);

const at = new Date().toISOString();
const event = (kind: string, subject: string, payload: Record<string, unknown> = {}, actor: string | null = "Ana"): AuditEventRow => ({ id: `${kind}-${subject}`, kind, actor, actor_id: actor ? "u1" : null, subject, payload, at });

describe("audit sentences", () => {
  it("names who did what to whom", () => {
    expect(auditSentence(event("invitation.created", "carol@example.com", { role: "member" }))).toBe("Ana invited carol@example.com as member");
    expect(auditSentence(event("invitation.accepted", "carol@example.com", {}, "Carol"))).toBe("Carol accepted the invitation for carol@example.com");
    expect(auditSentence(event("invitation.cancelled", "carol@example.com"))).toBe("Ana cancelled the invitation for carol@example.com");
    expect(auditSentence(event("member.added", "Eve", { role: "member" }))).toBe("Ana added Eve to the organization as member");
    expect(auditSentence(event("member.role_changed", "Dan", { before: "member", after: "admin" }))).toBe("Ana changed Dan's organization role: member → admin");
    expect(auditSentence(event("member.removed", "Dan"))).toBe("Ana removed Dan from the organization");
    expect(auditSentence(event("member.left", "Dan", {}, "Dan"))).toBe("Dan left the organization");
    expect(auditSentence(event("team.updated", "Core 2", { before: "Core", after: "Core 2" }))).toBe("Ana renamed the team Core to Core 2");
    expect(auditSentence(event("team.deleted", "Core"))).toBe("Ana deleted the team Core");
    expect(auditSentence(event("team.member_added", "Dan", { team: { name: "Core" }, after: "developer" }))).toBe("Ana added Dan to Core as developer");
    expect(auditSentence(event("team.member_removed", "Dan", { team: { name: "Core" }, before: "developer" }))).toBe("Ana removed Dan from Core");
    expect(auditSentence(event("team.member_role_changed", "Dan", { team: { name: "Core" }, before: "developer", after: "maintainer" }))).toBe("Ana changed Dan's role in Core: developer → maintainer");
    expect(auditSentence(event("protection.default_changed", "default branch protection", { before: false, after: true }))).toBe("Ana turned the default branch protection on");
    expect(auditSentence(event("organization.imported", "acme", { outcome: "failed", error: "refused" }))).toBe("Ana's import of acme failed");
  });

  it("says how an approved request ran", () => {
    expect(auditSentence(event("approval.executed", "demo 1.2.3 → prod", { outcome: "ok", job: "j1" }))).toBe("Ana's approved request demo 1.2.3 → prod ran");
    expect(auditSentence(event("approval.executed", "demo 1.2.3 → prod", { outcome: "failed", job: "j1" }))).toBe("Ana's approved request demo 1.2.3 → prod failed when it ran");
    expect(auditDetail(event("approval.executed", "demo", { outcome: "failed", job: "j1", detail: "mock: failure" }))).toBe("mock: failure · job j1");
  });

  it("details an import's counts and an invitation's teams", () => {
    expect(auditDetail(event("organization.imported", "acme", { outcome: "succeeded", counts: { projects: 2, apps: 3, teams: 0 } }))).toBe("2 projects · 3 apps");
    expect(auditDetail(event("invitation.created", "carol@example.com", { teams: [{ name: "Core", role: "deployer" }] }))).toBe("Core (deployer)");
    expect(auditDetail(event("team.member_added", "Dan", { approved: true, approval: "r1" }))).toBe("through an approved request");
  });

  it("details who an import seated and invited", () => {
    expect(auditDetail(event("member.added", "Bob", { email: "bob@example.com", teams: [{ name: "General", role: "deployer" }], imported_from: "acme" }))).toBe("bob@example.com · General (deployer) · imported from acme");
    expect(auditDetail(event("invitation.created", "bob@example.com", { teams: [{ name: "General", role: "developer" }], imported_from: "acme" }))).toBe("General (developer) · imported from acme");
    expect(auditDetail(event("team.member_added", "Bob", { team: { name: "Platform" }, after: "deployer", imported_from: "acme" }))).toBe("imported from acme");
    expect(auditDetail(event("member.role_changed", "Dan", { email: "dan@example.com", before: "member", after: "admin" }))).toBe("dan@example.com");
  });
});

describe("AuditTable", () => {
  it("lists the changes with their status", () => {
    const items = [event("team.member_added", "Dan", { team: { name: "Core" }, after: "developer", approved: true }), event("organization.imported", "acme", { outcome: "failed", error: "GitHub refused the token" })];
    render(<AuditTable page={{ items, total: 2, page: 1, per: 10 }} />);
    expect(screen.getAllByText("Ana added Dan to Core as developer").length).toBeGreaterThan(0);
    expect(screen.getAllByText("approved").length).toBeGreaterThan(0);
    expect(screen.getAllByText("failed").length).toBeGreaterThan(0);
    expect(screen.getAllByText("GitHub refused the token").length).toBeGreaterThan(0);
  });

  it("says nothing changed yet when empty", () => {
    render(<AuditTable page={{ items: [], total: 0, page: 1, per: 10 }} />);
    expect(screen.getAllByText("No changes yet").length).toBeGreaterThan(0);
  });
});
