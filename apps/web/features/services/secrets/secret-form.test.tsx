import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SecretRow } from "@/lib/v1";

const actions = vi.hoisted(() => ({ writeSecret: vi.fn() }));
const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import { SecretForm } from "./secret-form";

const stamp = "2026-12-01T00:00:00Z";

const row: SecretRow = {
  id: "s1",
  name: "DATABASE_URL",
  version: 2,
  scopes: [{ scope: "dev", state: "applied", version: 2, error: "", updated_at: stamp }],
  created_by: null,
  updated_by: null,
  created_at: stamp,
  updated_at: stamp,
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("SecretForm", () => {
  it("creates a secret with its value and scopes, then returns to secrets", async () => {
    actions.writeSecret.mockResolvedValue({ ok: true, data: { ...row, id: "s2", name: "API_KEY", version: 1 } });
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev", "prod"]} canWrite />);

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "API_KEY" } });
    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "s3cr3t" } });
    fireEvent.click(screen.getByLabelText("dev"));
    fireEvent.click(screen.getByRole("button", { name: "Create secret" }));

    await waitFor(() => expect(actions.writeSecret).toHaveBeenCalledWith("p1", "a1", { id: null, name: "API_KEY", value: "s3cr3t", scopes: ["dev"] }));
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/b/services/secrets?saved=API_KEY&v=1"));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("preselects the only scope", () => {
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev"]} canWrite />);

    expect(screen.getByLabelText("dev")).toBeChecked();
  });

  it("updates an existing secret keeping its scopes and no name field", async () => {
    actions.writeSecret.mockResolvedValue({ ok: true, data: row });
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev", "prod"]} secret={row} canWrite />);

    expect(screen.queryByLabelText("Name")).toBeNull();
    expect(screen.getByLabelText("dev")).toBeChecked();
    expect(screen.getByLabelText("prod")).not.toBeChecked();
    expect(screen.getByText("A scope left out loses its value.")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "n3w" } });
    fireEvent.click(screen.getByRole("button", { name: "Save new version" }));

    await waitFor(() => expect(actions.writeSecret).toHaveBeenCalledWith("p1", "a1", { id: "s1", name: "DATABASE_URL", value: "n3w", scopes: ["dev"] }));
  });

  it("stays and names the scopes the backend refused", async () => {
    const failed = { ...row, scopes: [{ ...row.scopes[0], scope: "prod", state: "failed" as const }] };
    actions.writeSecret.mockResolvedValue({ ok: true, data: failed });
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["prod"]} secret={row} canWrite />);

    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "n3w" } });
    fireEvent.click(screen.getByRole("button", { name: "Save new version" }));

    expect(await screen.findByText(/prod: retry from the secret/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to Secrets" })).toHaveAttribute("href", "/b/services/secrets");
    expect(nav.push).not.toHaveBeenCalled();
  });

  it("shows the error and stays when the write fails", async () => {
    actions.writeSecret.mockResolvedValue({ ok: false, error: "backend down" });
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev"]} secret={row} canWrite />);

    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Save new version" }));

    expect(await screen.findByText("Could not save the secret")).toBeInTheDocument();
    expect(nav.push).not.toHaveBeenCalled();
  });

  it("blocks create until name, value and a scope are set", () => {
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev", "prod"]} canWrite />);

    expect(screen.getByRole("button", { name: "Create secret" })).toBeDisabled();
  });

  it("shows a message and no form without secrets.write", () => {
    render(<SecretForm projectId="p1" appId="a1" base="/b" scopes={["dev"]} canWrite={false} />);

    expect(screen.getByText(/secrets\.write/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create secret" })).toBeNull();
  });
});
