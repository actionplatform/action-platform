import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApprovalDetail } from "./approval-detail";
import { approvalRow, mergeRow, releaseRow, settingsRow, teamRow } from "./fixtures";

vi.mock("./actions", () => ({ decideApproval: vi.fn() }));

const now = Date.parse("2026-11-30T10:12:00Z");

function panel(name: string) {
  return within(screen.getByRole("region", { name }));
}

describe("ApprovalDetail", () => {
  afterEach(cleanup);

  it("shows a deploy with its readiness and dry run", () => {
    render(<ApprovalDetail approval={approvalRow()} now={now} />);
    expect(screen.getByRole("region", { name: "Readiness" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Dry run" })).toBeInTheDocument();
    expect(screen.getByText("Live now")).toBeInTheDocument();
  });

  it("shows the reason a hotfix deployed during a freeze names", () => {
    render(<ApprovalDetail approval={approvalRow({ snapshot: { ...approvalRow().snapshot, reason: "checkout is down" } })} now={now} />);
    expect(screen.getByText("Hotfix reason")).toBeInTheDocument();
    expect(screen.getByText("checkout is down")).toBeInTheDocument();
  });

  it("shows a release with its versions, changelog and steps", () => {
    render(<ApprovalDetail approval={releaseRow()} now={now} />);
    const release = panel("Release");
    expect(release.getByText("0.71.0")).toBeInTheDocument();
    expect(release.getByText("0.72.0")).toBeInTheDocument();
    expect(release.getByText("1234567")).toBeInTheDocument();
    expect(release.getByText(/feat: counts/)).toBeInTheDocument();
    expect(release.getByText("Tag v0.72.0")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Readiness" })).toBeNull();
    expect(screen.queryByText("Live now")).toBeNull();
  });

  it("links a merge to its pull request and lists its problems", () => {
    render(<ApprovalDetail approval={mergeRow()} now={now} />);
    const merge = panel("Pull request");
    expect(merge.getByRole("link", { name: "#42" })).toHaveAttribute("href", "https://github.com/acme/stackin-api/pull/42");
    expect(merge.getByText("CI is still running")).toBeInTheDocument();
    expect(merge.getByText("fedcba9")).toBeInTheDocument();
  });

  it("shows a team change on no project under its team", () => {
    render(<ApprovalDetail approval={teamRow()} now={now} />);
    expect(screen.queryByText("Project")).toBeNull();
    const change = panel("Change");
    expect(change.getByText("Ana")).toBeInTheDocument();
    expect(change.getByText("developer")).toBeInTheDocument();
    expect(change.getByText("maintainer")).toBeInTheDocument();
  });

  it("highlights the keys a settings change changes", () => {
    render(<ApprovalDetail approval={settingsRow()} now={now} />);
    const rows = panel("Change").getAllByRole("listitem");
    expect(rows.filter((r) => r.hasAttribute("data-changed")).map((r) => r.textContent)).toEqual(["criticality (changed)Before: highAfter: critical"]);
  });

  it("shows what the approved call did", () => {
    render(<ApprovalDetail approval={settingsRow({ status: "approved", snapshot: { ...settingsRow().snapshot, outcome: { job: "j9", ok: false, error: "scope prod is gone" } } })} now={now} />);
    const outcome = panel("Outcome");
    expect(outcome.getByText("Failed")).toBeInTheDocument();
    expect(outcome.getByText("scope prod is gone")).toBeInTheDocument();
  });
});
