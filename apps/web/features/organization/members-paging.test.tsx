import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/organization/members",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./actions", () => ({ addMember: vi.fn(), changeRole: vi.fn(), inviteMember: vi.fn(), kickMember: vi.fn(), resendInvitation: vi.fn(), revokeInvitation: vi.fn() }));

import { MembersPanel } from "./members-panel";

const roles = [{ id: "member", label: "Member", description: "Works in teams" }] as never;

const invitations = Array.from({ length: 12 }, (_, i) => ({ id: `i${i + 1}`, email: `p${i + 1}@acme.io`, login: null, teams: [], teamRoles: [], role: "member", inviter: "Ana", expiresAt: "2026-12-30T00:00:00Z", emailState: "sent", emailError: null }));

function panel() {
  return render(<MembersPanel org={{ name: "Acme", slug: "acme" }} members={[]} paging={{ total: 0, page: 1, per: 10 }} invitations={invitations} me="u0" canManage origin="https://acme.test" roles={roles} teams={[]} teamRoles={[]} />);
}

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("Pending invitations paging", () => {
  it("shows the first ten invitations", () => {
    panel();
    expect(screen.getByText("1–10 of 12 invitations")).toBeInTheDocument();
  });

  it("reads its own page key and clamps it", () => {
    nav.search = "invitations_page=7";
    panel();
    expect(screen.getByText("11–12 of 12 invitations")).toBeInTheDocument();
  });

  it("writes its page to the URL without touching the members page", () => {
    nav.search = "members_page=3";
    panel();
    fireEvent.click(screen.getAllByRole("button", { name: "Next page" })[1]);
    expect(nav.replace).toHaveBeenCalledWith("/organization/members?members_page=3&invitations_page=2", { scroll: false });
  });
});
