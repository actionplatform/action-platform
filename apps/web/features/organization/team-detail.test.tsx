import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TeamDetail } from "./team-detail";

type Answer = { ok: true; data: null } | { ok: true; held: { approval: string; message: string } };
const changeTeamRole = vi.fn<(team: string, user: string, role: string) => Promise<Answer>>(async () => ({ ok: true, data: null }));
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

type Row = { id: string; userId: string; name: string; email: string | null; role: string };
const ANA: Row = { id: "u1", userId: "u1", name: "Ana", email: "ana@acme.io", role: "developer" };

function team(canManageMembers: boolean, members: Row[] = [ANA]) {
  return (
    <TeamDetail
      team={{ id: "t1", name: "Platform", description: "", oncall: "", supportName: "", supportUrl: "" }}
      members={members}
      membersPaging={{ total: members.length, page: 1, per: 10 }}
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

  it("links a role change held for an approval instead of saying it changed", async () => {
    changeTeamRole.mockResolvedValueOnce({ ok: true, held: { approval: "r5", message: "waiting for approval: r5" } });
    render(team(true));
    fireEvent.click(screen.getAllByRole("combobox", { name: /Team role of Ana/ })[0]);
    fireEvent.click(within(await screen.findByRole("listbox")).getByText("Viewer"));
    const notice = await screen.findByRole("status", { name: "Waiting for approval" });
    expect(within(notice).getByRole("link", { name: /Open the request/ })).toHaveAttribute("href", "/approvals/r5");
  });

  it("shows the e-mails the API sent and hides the column when it sent none", () => {
    render(team(false, [ANA, { id: "u2", userId: "u2", name: "Bob", email: null, role: "viewer" }]));
    expect(screen.getAllByRole("columnheader", { name: "Email" }).length).toBeGreaterThan(0);
    expect(screen.getAllByText("ana@acme.io").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Hidden").length).toBeGreaterThan(0);
    cleanup();
    render(team(false, [{ ...ANA, email: null }]));
    expect(screen.queryByRole("columnheader", { name: "Email" })).toBeNull();
  });

  it("offers no add or remove to someone who cannot manage the team", () => {
    render(team(false));
    expect(screen.queryByRole("button", { name: /Add member/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Remove Ana/ })).toBeNull();
  });
});

describe("TeamDetail projects paging", () => {
  afterEach(cleanup);

  const projects = Array.from({ length: 12 }, (_, i) => ({ id: `p${i + 1}`, name: `Project ${i + 1}`, slug: "", description: null }));

  it("shows ten projects and the range", () => {
    render(
      <TeamDetail team={{ id: "t1", name: "Platform", description: "", oncall: "", supportName: "", supportUrl: "" }} members={[ANA]} membersPaging={{ total: 1, page: 1, per: 10 }} candidates={[]} projects={projects} candidatesProjects={[]} roles={roles} canManage={false} canManageMembers={false} />,
    );
    expect(screen.getByText("1–10 of 12 projects")).toBeInTheDocument();
  });
});
