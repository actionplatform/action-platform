import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LeaveOrganizationCard } from "./leave-organization-card";

const push = vi.fn();
const leaveOrganization = vi.fn<() => Promise<{ ok: true; data: { next: string | null } } | { ok: false; error: string }>>(async () => ({ ok: true, data: { next: "o2" } }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("./actions", () => ({ leaveOrganization: () => leaveOrganization() }));

describe("LeaveOrganizationCard", () => {
  afterEach(() => {
    cleanup();
    push.mockClear();
    leaveOrganization.mockClear();
  });

  it("asks inline before leaving, without a dialog", () => {
    render(<LeaveOrganizationCard name="Acme" lastOwner={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Leave organization" }));

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText(/lose every project and team in Acme/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Leave Acme" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("button", { name: "Leave Acme" })).toBeNull();
    expect(leaveOrganization).not.toHaveBeenCalled();
  });

  it("leaves and goes to the projects of the next organization", async () => {
    render(<LeaveOrganizationCard name="Acme" lastOwner={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Leave organization" }));
    fireEvent.click(screen.getByRole("button", { name: "Leave Acme" }));

    await waitFor(() => expect(leaveOrganization).toHaveBeenCalled());
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects"));
  });

  it("goes to create an organization when none is left", async () => {
    leaveOrganization.mockResolvedValueOnce({ ok: true, data: { next: null } });
    render(<LeaveOrganizationCard name="Acme" lastOwner={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Leave organization" }));
    fireEvent.click(screen.getByRole("button", { name: "Leave Acme" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/orgs/new"));
  });

  it("shows why it failed", async () => {
    leaveOrganization.mockResolvedValueOnce({ ok: false, error: "the organization needs at least one owner" });
    render(<LeaveOrganizationCard name="Acme" lastOwner={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Leave organization" }));
    fireEvent.click(screen.getByRole("button", { name: "Leave Acme" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("at least one owner");
    expect(push).not.toHaveBeenCalled();
  });

  it("keeps the last owner in and says why", () => {
    render(<LeaveOrganizationCard name="Acme" lastOwner />);

    expect(screen.getByRole("button", { name: "Leave organization" })).toBeDisabled();
    expect(screen.getByText(/last owner/)).toBeInTheDocument();
  });
});
