import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HealthCard } from "../health-card";
import type { AppView } from "../model";
import { ActivityPanel } from "./activity-panel";
import { OverviewColumns } from "./layout";

vi.mock("../actions", () => ({ gitflowFixPrompt: vi.fn() }));

const view = { projectId: "p1", registryId: "r1", branch: "develop", workingTree: "clean", changes: [], health: { branch: "develop", ok: true, checked_commits: 0, problems: [], stable: null, behind: [] } } as unknown as AppView;

function renderOverview() {
  return render(
    <OverviewColumns
      health={<HealthCard view={view} sync={null} />}
      branch={<section aria-label="Current branch">develop</section>}
      scopes={<section aria-label="Live health" />}
      activity={<ActivityPanel events={[]} base="/projects/p1/apps/a1" />}
      side={<section aria-label="Readiness" />}
    />,
  );
}

describe("OverviewColumns", () => {
  afterEach(cleanup);

  it("puts repository health first, above the current branch and the activity", () => {
    renderOverview();
    const health = screen.getByText("Repository health");
    const branch = screen.getByRole("region", { name: "Current branch" });
    const activity = screen.getByText("Recent activity");
    expect(health.compareDocumentPosition(branch) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(branch.compareDocumentPosition(activity) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("puts the live health of the scopes between the branch and the activity", () => {
    renderOverview();
    const branch = screen.getByRole("region", { name: "Current branch" });
    const scopes = screen.getByRole("region", { name: "Live health" });
    const activity = screen.getByText("Recent activity");
    expect(branch.compareDocumentPosition(scopes) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(scopes.compareDocumentPosition(activity) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("has no environments or recent commits card", () => {
    renderOverview();
    expect(screen.queryByText("Environments")).not.toBeInTheDocument();
    expect(screen.queryByText("Recent commits")).not.toBeInTheDocument();
  });
});
