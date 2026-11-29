import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TeamDetail } from "./team-detail";

const changeTeamRole = vi.fn<(team: string, user: string, role: string) => Promise<{ ok: true; data: null }>>(async () => ({ ok: true, data: null }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));
vi.mock("./teams-actions", () => ({
  addMemberToTeam: vi.fn(),
  changeTeamRole: (team: string, user: string, role: string) => changeTeamRole(team, user, role),
  editTeam: vi.fn(),
  removeMemberFromTeam: vi.fn(),
  removeTeam: vi.fn(),
  setProjectTeam: vi.fn(),
}));

const roles = [
  { id: "maintainer", label: "Maintainer", description: "Runs the team" },
  { id: "developer", label: "Developer", description: "Ships code" },
  { id: "viewer", label: "Viewer", description: "Reads" },
];

function team(canManageMembers: boolean) {
  return (
    <TeamDetail
      team={{ id: "t1", name: "Platform", description: "" }}
      members={[{ id: "u1", userId: "u1", name: "Ana", email: "ana@acme.io", role: "developer" }]}
      membersPaging={{ total: 1, page: 1, per: 10 }}
      candidates={[]}
      projects={[]}
      candidatesProjects={[]}
      roles={roles}
      canManage={false}
      canManageMembers={canManageMembers}
    />
  );
}

describe("TeamDetail roles", () => {
  Element.prototype.scrollIntoView = vi.fn();

  afterEach(() => {
    cleanup();
    changeTeamRole.mockClear();
  });

  it("shows the member's team role in a disabled select to someone who cannot manage the team", () => {
    render(team(false));
    const selects = screen.getAllByRole("combobox", { name: /Team role of Ana/ });
    for (const select of selects) {
      expect(select).toBeDisabled();
      expect(select).toHaveTextContent("Developer");
    }
  });

  it("lets a maintainer change the role through the action", async () => {
    render(team(true));
    const select = screen.getAllByRole("combobox", { name: /Team role of Ana/ })[0];
    expect(select).toBeEnabled();
    fireEvent.click(select);
    fireEvent.click(within(await screen.findByRole("listbox")).getByText("Viewer"));
    await waitFor(() => expect(changeTeamRole).toHaveBeenCalledWith("t1", "u1", "viewer"));
  });

  it("offers no add or remove to someone who cannot manage the team", () => {
    render(team(false));
    expect(screen.queryByRole("button", { name: /Add member/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Remove Ana/ })).toBeNull();
  });
});
