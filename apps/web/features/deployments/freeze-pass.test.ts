import { describe, expect, it } from "vitest";
import type { ApprovalProjectPreview } from "@/lib/v1";
import { approverGap, freezePassOf, requestBlocker } from "./freeze-pass";

describe("freezePassOf", () => {
  it("reads the freeze check of the readiness", () => {
    expect(freezePassOf([{ id: "aws.permissions", ok: true, severity: "error" }])).toBe("open");
    expect(freezePassOf([{ id: "scope.freeze", ok: false, severity: "warning" }])).toBe("hotfix");
    expect(freezePassOf([{ id: "scope.freeze", ok: false, severity: "error" }])).toBe("frozen");
    expect(freezePassOf(null)).toBe("open");
  });
});

type Row = ApprovalProjectPreview["actions"][number];

function previewOf(row: Partial<Row> = {}): ApprovalProjectPreview {
  const actions = ["deploy_critical", "deploy_high_medium", "deploy_test_low"].map((action) => ({ action, enabled: false, required: 1, approvers: [{ user_id: "u1", name: "Bea", rules: ["team_role:maintainer"] }], count: 1, escalated: false, sole_approver: true, text: "Resolves to 1 person: Bea.", warnings: [], ...(action === "deploy_critical" ? row : {}) })) as Row[];
  return { project_id: "p1", project_name: "Shop", source: "organization", team: null, escalation: [], actions };
}

describe("approverGap", () => {
  it("is null while someone approves the scope's row", () => {
    expect(approverGap(previewOf(), "critical")).toBeNull();
    expect(approverGap(null, "critical")).toBeNull();
  });

  it("says why nobody can approve", () => {
    const preview = previewOf({ count: 0, approvers: [], warnings: [{ code: "empty_role", message: "Nobody in the team holds the deployer role.", role: "deployer" }] });
    expect(approverGap(preview, "critical")).toContain("Nobody in the team holds the deployer role.");
    expect(approverGap(preview, "critical")).toContain("stay blocked until it expires");
  });
});

describe("requestBlocker", () => {
  it("needs app.release, an approver and a reason", () => {
    expect(requestBlocker({ canRelease: false, gap: null, reason: "x" })).toContain("cannot deploy");
    expect(requestBlocker({ canRelease: true, gap: "No approver", reason: "x" })).toBe("No approver");
    expect(requestBlocker({ canRelease: true, gap: null, reason: "  " })).toContain("Say why");
    expect(requestBlocker({ canRelease: true, gap: null, reason: "checkout is down" })).toBeNull();
  });
});
