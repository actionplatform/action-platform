import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OrganizationCard } from "./organization-card";

const renameOrganization = vi.fn<(name: string) => Promise<{ ok: true; data: { name: string } } | { ok: false; error: string }>>(async (name) => ({ ok: true, data: { name } }));
vi.mock("./actions", () => ({ renameOrganization: (name: string) => renameOrganization(name) }));

describe("OrganizationCard", () => {
  afterEach(() => {
    cleanup();
    renameOrganization.mockClear();
  });

  it("shows no Edit action to someone who cannot manage the organization", () => {
    render(<OrganizationCard name="Acme" slug="acme" role="developer" canManage={false} />);
    expect(screen.getByText("Acme")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /edit/i })).toBeNull();
  });

  it("saves the trimmed name through the action", async () => {
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "  Acme Inc  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(renameOrganization).toHaveBeenCalledWith("Acme Inc"));
    await waitFor(() => expect(screen.queryByLabelText("Name")).toBeNull());
  });

  it("does not save a blank name", () => {
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "   " } });
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("shows the refusal and keeps the form open", async () => {
    renameOrganization.mockResolvedValueOnce({ ok: false, error: "your role (developer) lacks org.manage" });
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Other" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/lacks org.manage/)).toBeInTheDocument();
    expect(screen.getByLabelText("Name")).toBeInTheDocument();
  });
});
