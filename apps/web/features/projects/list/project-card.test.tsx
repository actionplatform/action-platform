import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProjectCard, type ProjectItem } from "./project-card";

const mocks = vi.hoisted(() => ({ archiveProject: vi.fn(), refresh: vi.fn() }));
vi.mock("@/features/projects/actions", () => ({ archiveProject: mocks.archiveProject }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: mocks.refresh }) }));
vi.mock("./project-dialogs", () => ({ AssignTeamDialog: () => null, DeleteProjectDialog: () => null }));
vi.mock("./move-apps-dialog", () => ({ MoveAppsDialog: () => null }));

const base: ProjectItem = { id: "p1", name: "Shop", slug: "shop", description: null, apps: 1, appList: [{ id: "a1", name: "web" }], teamId: null, teamName: null, updatedAt: "", canManage: true };

function openMenu() {
  fireEvent.click(screen.getByRole("button", { name: "More actions for Shop" }));
}

describe("ProjectCard", () => {
  beforeEach(() => {
    mocks.archiveProject.mockReset();
    mocks.refresh.mockReset();
  });
  afterEach(cleanup);

  it("marks an archived project", () => {
    render(<ProjectCard project={{ ...base, archived: true }} teams={[]} anyTeam={false} />);

    expect(screen.getByText("Archived")).toBeTruthy();
  });

  it("archives an active project", async () => {
    mocks.archiveProject.mockResolvedValue({ ok: true, data: null });
    render(<ProjectCard project={base} teams={[]} anyTeam={false} />);
    openMenu();
    fireEvent.click(screen.getByRole("menuitem", { name: /Archive project/ }));

    await waitFor(() => expect(mocks.archiveProject).toHaveBeenCalledWith("p1", true));
    expect(mocks.refresh).toHaveBeenCalled();
  });

  it("reactivates an archived project", async () => {
    mocks.archiveProject.mockResolvedValue({ ok: true, data: null });
    render(<ProjectCard project={{ ...base, archived: true }} teams={[]} anyTeam={false} />);
    openMenu();
    fireEvent.click(screen.getByRole("menuitem", { name: /Reactivate project/ }));

    await waitFor(() => expect(mocks.archiveProject).toHaveBeenCalledWith("p1", false));
  });
});
