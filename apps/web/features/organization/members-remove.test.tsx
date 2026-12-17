import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/organization/members", useSearchParams: () => new URLSearchParams() }));
vi.mock("./actions", () => ({ addMember: vi.fn(), changeRole: vi.fn(), inviteMember: vi.fn(), kickMember: vi.fn(), resendInvitation: vi.fn(), revokeInvitation: vi.fn() }));

import { MembersPanel } from "./members-panel";

const roles = [{ id: "owner", label: "Owner", description: "Everything" }] as never;

afterEach(cleanup);

describe("Remove member button", () => {
  it("explains why the signed-in member cannot be removed", () => {
    const self = { id: "u0", userId: "u0", name: "Me", email: null, role: "owner", teams: [] };
    render(<MembersPanel org={{ name: "Acme", slug: "acme" }} members={[self]} paging={{ total: 1, page: 1, per: 10 }} invitations={[]} me="u0" canManage origin="https://acme.test" roles={roles} teams={[]} teamRoles={[]} />);
    const button = screen.getAllByRole("button", { name: "Remove Me" })[0];
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("title", "You cannot remove yourself");
  });

  it("keeps the plain title for another member", () => {
    const ana = { id: "u1", userId: "u1", name: "Ana", email: null, role: "owner", teams: [] };
    render(<MembersPanel org={{ name: "Acme", slug: "acme" }} members={[ana]} paging={{ total: 1, page: 1, per: 10 }} invitations={[]} me="u0" canManage origin="https://acme.test" roles={roles} teams={[]} teamRoles={[]} />);
    expect(screen.getAllByRole("button", { name: "Remove Ana" })[0]).toHaveAttribute("title", "Remove member");
  });
});
