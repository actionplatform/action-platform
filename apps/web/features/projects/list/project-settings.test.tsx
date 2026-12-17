import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectSettings } from "./project-settings";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));
vi.mock("./actions", () => ({ assignTeam: vi.fn(), removeProject: vi.fn() }));

const project = { id: "p1", name: "acme/storefront", teamId: null, apps: 0 };

describe("ProjectSettings", () => {
  afterEach(cleanup);

  it("renders the Live slot between Owning team and Danger zone", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} live={<section aria-label="Live panel" />} />);
    const regions = screen.getAllByRole("region").map((r) => r.getAttribute("aria-label"));
    expect(regions).toEqual(["Owning team", "Live panel", "Danger zone"]);
  });

  it("renders the agent sessions slot after the Live one", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} live={<section aria-label="Live panel" />} agents={<section aria-label="Agent panel" />} />);
    const regions = screen.getAllByRole("region").map((r) => r.getAttribute("aria-label"));
    expect(regions).toEqual(["Owning team", "Live panel", "Agent panel", "Danger zone"]);
  });

  it("offers Assign to team when no team owns the project", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} />);
    expect(screen.getByText("No team assigned")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Assign to team" })).toBeInTheDocument();
  });

  it("shows the team and offers Change team when one owns it", () => {
    render(<ProjectSettings project={{ ...project, teamId: "t1" }} teamName="Platform" teams={[{ id: "t1", name: "Platform" }]} anyTeam />);
    expect(screen.getByText("Platform")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Change team" })).toBeInTheDocument();
  });

  it("keeps Delete disabled until the exact project name is typed", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} />);
    expect(screen.getByText(/permanently removes all its apps/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Delete project" }));
    const dialog = screen.getByRole("dialog");
    const confirm = Array.from(dialog.querySelectorAll("button")).find((b) => b.textContent === "Delete project") as HTMLButtonElement;
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: "acme/store" } });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: "acme/storefront" } });
    expect(confirm).toBeEnabled();
  });
});
