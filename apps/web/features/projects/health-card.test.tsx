import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HealthCard } from "./health-card";
import type { AppView } from "./model";

vi.mock("./actions", () => ({ gitflowFixPrompt: vi.fn() }));

function view(over: Partial<AppView["health"]> = {}) {
  return { projectId: "p1", registryId: "r1", branch: "develop", workingTree: "clean", changes: [], health: { branch: "develop", ok: true, checked_commits: 0, problems: [], stable: null, behind: [], ...over } } as unknown as AppView;
}

describe("branch policy: develop behind the stable branch", () => {
  afterEach(cleanup);

  it("lists the commits develop lacks with the sync action", () => {
    render(<HealthCard view={view({ stable: "main", behind: [{ sha: "h1abcdef", subject: "fix(auth): expiry" }] })} sync={<button type="button">Sync develop</button>} />);
    expect(screen.getByText("develop behind main: 1 commit")).toBeInTheDocument();
    expect(screen.getByText("h1abcde fix(auth): expiry")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sync develop" })).toBeInTheDocument();
  });

  it("says develop holds main when nothing is missing", () => {
    render(<HealthCard view={view({ stable: "main" })} />);
    expect(screen.getByText(/develop holds every commit of/)).toHaveTextContent("develop holds every commit of main");
  });

  it("says nothing without a develop branch", () => {
    render(<HealthCard view={view()} sync={<button type="button">Sync develop</button>} />);
    expect(screen.queryByText(/develop behind/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Sync develop" })).toBeNull();
  });
});
