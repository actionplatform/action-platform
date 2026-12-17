import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProjectItem } from "./project-card";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("@/features/projects/actions", () => ({ archiveProject: vi.fn() }));
vi.mock("./project-dialogs", () => ({ AssignTeamDialog: () => null, DeleteProjectDialog: () => null }));
vi.mock("./move-apps-dialog", () => ({ MoveAppsDialog: () => null }));
vi.mock("./new-project-form", () => ({ NewProjectDialog: () => null }));

import { ProjectsView } from "./projects-view";

function project(n: number): ProjectItem {
  const id = String(n).padStart(2, "0");
  return { id: `p${id}`, name: `Shop ${id}`, slug: `shop-${id}`, description: null, apps: 1, appList: [], teamId: null, teamName: null, updatedAt: `2026-01-${id}`, canManage: true };
}

const projects = Array.from({ length: 12 }, (_, i) => project(i + 1));

function view() {
  return render(<ProjectsView projects={projects} teams={[]} anyTeam={false} canCreate inNoTeam={false} />);
}

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("ProjectsView pagination", () => {
  it("shows nine cards on the first page", () => {
    view();
    expect(screen.getAllByRole("link", { name: /^Open Shop/ })).toHaveLength(9 * 2);
    expect(screen.getByText("1–9 of 12 projects")).toBeInTheDocument();
  });

  it("shows the rest on the second page", () => {
    nav.search = "projects_page=2";
    view();
    expect(screen.getByText("10–12 of 12 projects")).toBeInTheDocument();
  });

  it("clamps a page past the end to the last page", () => {
    nav.search = "projects_page=9";
    view();
    expect(screen.getByText("10–12 of 12 projects")).toBeInTheDocument();
  });

  it("writes the page to the URL when the next page is asked for", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/projects?projects_page=2", { scroll: false });
  });

  it("drops the page when the search changes", () => {
    nav.search = "projects_page=2";
    view();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "Shop 0" } });
    expect(nav.replace).toHaveBeenCalledWith("/projects", { scroll: false });
  });
});
