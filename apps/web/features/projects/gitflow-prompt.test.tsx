import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HealthCard } from "./health-card";
import type { AppView } from "./model";

const mocks = vi.hoisted(() => ({ gitflowFixPrompt: vi.fn() }));
vi.mock("./actions", () => ({ gitflowFixPrompt: mocks.gitflowFixPrompt }));

const MARKDOWN = "# Fix the git-flow problems of demo\n\n## Goal\n";

function view(over: Partial<AppView["health"]> = {}) {
  return { projectId: "p1", registryId: "r1", branch: "login-fix", workingTree: "clean", changes: [], health: { branch: "login-fix", ok: false, checked_commits: 2, problems: ["not a conventional commit: 'Fix login'"], ...over } } as unknown as AppView;
}

describe("git-flow fix prompt", () => {
  beforeEach(() => {
    mocks.gitflowFixPrompt.mockReset();
    mocks.gitflowFixPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
  });
  afterEach(cleanup);

  it("is offered with the audit problems and previews the brief", async () => {
    render(<HealthCard view={view()} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy fix prompt" }));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("## Goal");
    expect(mocks.gitflowFixPrompt).toHaveBeenCalledWith("p1", "r1");
  });

  it("shows the error when the platform refuses", async () => {
    mocks.gitflowFixPrompt.mockResolvedValue({ ok: false, error: "app not found" });
    render(<HealthCard view={view()} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy fix prompt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("app not found");
  });

  it("is not offered when the audit passes", () => {
    render(<HealthCard view={view({ ok: true, problems: [] })} />);
    expect(screen.queryByRole("button", { name: "Copy fix prompt" })).toBeNull();
  });
});
