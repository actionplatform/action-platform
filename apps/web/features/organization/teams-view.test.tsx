import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/organization/teams",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./teams-actions", () => ({ newTeam: vi.fn() }));

import { type TeamItem, TeamsView } from "./teams-view";

const teams: TeamItem[] = Array.from({ length: 11 }, (_, i) => ({ id: `t${i + 1}`, name: `Team ${i + 1}`, slug: `team-${i + 1}`, description: null, members: 1, projects: 0 }));

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("TeamsView pagination", () => {
  it("shows nine team cards per page", () => {
    render(<TeamsView teams={teams} canManage />);
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(9);
    expect(screen.getByText("1–9 of 11 teams")).toBeInTheDocument();
  });

  it("reads the page from the URL and clamps it", () => {
    nav.search = "teams_page=7";
    render(<TeamsView teams={teams} canManage />);
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(2);
    expect(screen.getByText("10–11 of 11 teams")).toBeInTheDocument();
  });

  it("moves to the next page through the URL", () => {
    render(<TeamsView teams={teams} canManage />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/organization/teams?teams_page=2", { scroll: false });
  });

  it("shows the empty state without a footer", () => {
    render(<TeamsView teams={[]} canManage />);
    expect(screen.getByText("No teams yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
  });
});
