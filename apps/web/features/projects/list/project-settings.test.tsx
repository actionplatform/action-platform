import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectSettings } from "./project-settings";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));
vi.mock("./actions", () => ({ assignProject: vi.fn(), deleteProject: vi.fn() }));

const project = { id: "p1", name: "acme/storefront", teamId: null, apps: 0 };

describe("ProjectSettings", () => {
  afterEach(cleanup);

  it("renders the Live slot between Team and Danger zone", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} live={<section aria-label="Live panel" />} />);
    const headings = screen.getAllByRole("heading").map((h) => h.textContent);
    expect(headings).toEqual(["Team", "Danger zone"]);
    expect(screen.getByRole("region", { name: "Live panel" })).toBeInTheDocument();
  });

  it("renders the agent sessions slot after the Live one", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} live={<section aria-label="Live panel" />} agents={<section aria-label="Agent panel" />} />);
    const regions = screen.getAllByRole("region").map((r) => r.getAttribute("aria-label"));
    expect(regions).toEqual(["Live panel", "Agent panel"]);
  });

  it("leaves the slot out when there is none", () => {
    render(<ProjectSettings project={project} teamName={null} teams={[]} anyTeam={false} />);
    expect(screen.queryByRole("region", { name: "Live panel" })).toBeNull();
  });
});
