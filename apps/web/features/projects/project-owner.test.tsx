import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ProjectOwner } from "./project-owner";

describe("ProjectOwner", () => {
  afterEach(cleanup);

  it("names the team that owns the project", () => {
    render(<ProjectOwner projectId="p1" team={{ id: "t1", name: "Platform" }} isAdmin={false} />);
    expect(screen.getByText(/Owned by team/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Platform" })).toHaveAttribute("href", "/organization/teams/t1");
  });

  it("tells an admin to assign a team when none owns the project", () => {
    render(<ProjectOwner projectId="p1" team={null} isAdmin />);
    expect(screen.getByText(/No team owns this project/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Assign a team" })).toHaveAttribute("href", "/projects/p1/settings");
  });

  it("says nothing to someone else when there is no team", () => {
    const { container } = render(<ProjectOwner projectId="p1" team={null} isAdmin={false} />);
    expect(container).toBeEmptyDOMElement();
  });
});
