import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.hoisted(() => vi.fn());
const actions = vi.hoisted(() => ({ newTeam: vi.fn(async () => ({ ok: true, data: { id: "t9" } })), removeTeam: vi.fn(async () => ({ ok: true, data: null })) }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/organization/teams",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./teams-actions", () => ({ addMemberToTeam: vi.fn(), changeTeamRole: vi.fn(), editTeam: vi.fn(), removeMemberFromTeam: vi.fn(), removeTeam: actions.removeTeam, setProjectTeam: vi.fn(), newTeam: actions.newTeam }));

import { TeamDetail } from "./team-detail";
import { NewTeamButton } from "./teams-view";

beforeEach(() => {
  push.mockReset();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(cleanup);

describe("team routes", () => {
  it("opens a new team under the organization", async () => {
    render(<NewTeamButton />);
    fireEvent.click(screen.getByRole("button", { name: /New team/ }));
    fireEvent.change(await screen.findByPlaceholderText("Platform"), { target: { value: "Platform" } });
    fireEvent.click(screen.getByRole("button", { name: "Create team" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/organization/teams/t9"));
  });

  it("returns to the team list under the organization after deleting a team", async () => {
    render(<TeamDetail team={{ id: "t1", name: "Platform", description: "", oncall: "", supportName: "", supportUrl: "" }} members={[]} membersPaging={{ total: 0, page: 1, per: 10 }} candidates={[]} projects={[]} candidatesProjects={[]} roles={[]} canManage canManageMembers />);
    fireEvent.click(screen.getByRole("button", { name: /Delete team/ }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete team" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/organization/teams"));
  });
});
