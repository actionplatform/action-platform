import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OrganizationCard } from "./organization-card";

type Input = { name?: string; slug?: string };
const updateOrganization = vi.fn<(input: Input) => Promise<{ ok: true; data: { name: string; slug: string } } | { ok: false; error: string }>>(async (input) => ({ ok: true, data: { name: input.name ?? "Acme", slug: input.slug ?? "acme" } }));
vi.mock("./actions", () => ({ updateOrganization: (input: Input) => updateOrganization(input) }));

describe("OrganizationCard", () => {
  afterEach(() => {
    cleanup();
    updateOrganization.mockClear();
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

    await waitFor(() => expect(updateOrganization).toHaveBeenCalledWith({ name: "Acme Inc" }));
    await waitFor(() => expect(screen.queryByLabelText("Name")).toBeNull());
  });

  it("does not save a blank name", () => {
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "   " } });
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("shows the refusal and keeps the form open", async () => {
    updateOrganization.mockResolvedValueOnce({ ok: false, error: "your role (developer) lacks org.manage" });
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Other" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/lacks org.manage/)).toBeInTheDocument();
    expect(screen.getByLabelText("Name")).toBeInTheDocument();
  });

  it("warns that the old slug keeps working and sends only the slug", async () => {
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    expect(screen.queryByText(/keep working/)).toBeNull();
    fireEvent.change(screen.getByLabelText(/^Slug/), { target: { value: "acme-inc" } });
    expect(screen.getByText(/keep working/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(updateOrganization).toHaveBeenCalledWith({ slug: "acme-inc" }));
  });

  it("does not save a slug that is not lowercase words", () => {
    render(<OrganizationCard name="Acme" slug="acme" role="owner" canManage />);
    fireEvent.click(screen.getByRole("button", { name: /edit/i }));
    for (const bad of ["Acme", "a", "-acme", "acme-", "ac--me", "acme_inc", "ac me"]) {
      fireEvent.change(screen.getByLabelText(/^Slug/), { target: { value: bad } });
      expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    }
  });
});
