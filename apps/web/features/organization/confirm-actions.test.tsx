import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const teamActions = vi.hoisted(() => ({ removeMemberFromTeam: vi.fn(async () => ({ ok: true, data: null })) }));
const memberActions = vi.hoisted(() => ({ revokeInvitation: vi.fn(async () => ({ ok: true, data: null })) }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/organization",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./teams-actions", () => ({ addMemberToTeam: vi.fn(), changeTeamRole: vi.fn(), editTeam: vi.fn(), removeMemberFromTeam: teamActions.removeMemberFromTeam, removeTeam: vi.fn(), setProjectTeam: vi.fn() }));
vi.mock("./actions", () => ({ addMember: vi.fn(), changeRole: vi.fn(), inviteMember: vi.fn(), kickMember: vi.fn(), resendInvitation: vi.fn(), revokeInvitation: memberActions.revokeInvitation }));

import { MembersPanel } from "./members-panel";
import { TeamDetail } from "./team-detail";

const roles = [{ id: "developer", label: "Developer", description: "Ships code" }];
const ana = { id: "u1", userId: "u1", name: "Ana", email: "ana@acme.io", role: "developer" };

function team() {
  return <TeamDetail team={{ id: "t1", name: "Platform", description: "", oncall: "", supportName: "", supportUrl: "" }} members={[ana]} membersPaging={{ total: 1, page: 1, per: 10 }} candidates={[]} projects={[]} candidatesProjects={[]} roles={roles} canManage={false} canManageMembers />;
}

beforeEach(() => {
  vi.clearAllMocks();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(cleanup);

describe("destructive actions ask first", () => {
  it("removing a member from a team waits for a confirmation", async () => {
    render(team());
    fireEvent.click(screen.getAllByRole("button", { name: "Remove Ana from team" })[0]);
    expect(teamActions.removeMemberFromTeam).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Remove from team" }));
    await waitFor(() => expect(teamActions.removeMemberFromTeam).toHaveBeenCalledWith("t1", "u1"));
  });

  it("revoking an invitation waits for a confirmation", async () => {
    const invitation = { id: "i1", email: "bob@acme.io", login: null, teams: [], teamRoles: [], role: "member", inviter: "Ana", expiresAt: "2026-12-30T00:00:00Z", emailState: "off", emailError: null };
    render(<MembersPanel org={{ name: "Acme", slug: "acme" }} members={[]} paging={{ total: 0, page: 1, per: 10 }} invitations={[invitation]} me="u0" canManage origin="https://acme.test" roles={roles as never} teams={[]} teamRoles={[]} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Revoke invitation for bob@acme.io" })[0]);
    expect(memberActions.revokeInvitation).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Revoke invitation" }));
    await waitFor(() => expect(memberActions.revokeInvitation).toHaveBeenCalledWith("i1"));
  });
});
