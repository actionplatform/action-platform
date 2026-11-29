import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectsEmptyState } from "./projects-empty-state";

describe("ProjectsEmptyState", () => {
  afterEach(cleanup);

  it("tells a member in no team to ask to be added to one", () => {
    render(<ProjectsEmptyState inNoTeam />);
    expect(screen.getByText("You are not in a team yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create project" })).toBeNull();
  });

  it("offers to create a project to someone who can", () => {
    render(<ProjectsEmptyState onCreate={vi.fn()} />);
    expect(screen.getByText("No projects yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create project" })).toBeInTheDocument();
  });

  it("says the teams own nothing to someone who cannot create", () => {
    render(<ProjectsEmptyState />);
    expect(screen.getByText(/Your teams own no projects yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create project" })).toBeNull();
  });
});
