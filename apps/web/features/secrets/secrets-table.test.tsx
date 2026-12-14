import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SecretRow } from "@/lib/v1";
import { SecretsTable } from "./secrets-table";

const retrySecret = vi.fn();
const removeSecret = vi.fn();
vi.mock("./actions", () => ({
  retrySecret: (...args: unknown[]) => retrySecret(...args),
  removeSecret: (...args: unknown[]) => removeSecret(...args),
}));
const nav = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

const row: SecretRow = {
  id: "s1",
  name: "DATABASE_URL",
  version: 2,
  scopes: [
    { scope: "dev", state: "applied", version: 2, error: "", updated_at: "2026-12-01T00:00:00Z" },
    { scope: "prod", state: "failed", version: 1, error: "AccessDenied", updated_at: "2026-12-01T00:00:00Z" },
  ],
  created_by: null,
  updated_by: null,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

describe("SecretsTable", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("lists names and per-scope state, never a value", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete />);

    expect(screen.getAllByText("DATABASE_URL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("prod · failed").length).toBeGreaterThan(0);
    expect(screen.queryByRole("columnheader", { name: /value/i })).toBeNull();
  });

  it("links New secret to its own page", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[]} canWrite canDelete />);

    expect(screen.getByRole("link", { name: /new secret/i })).toHaveAttribute("href", "/projects/p1/apps/a1/services/secrets/new");
  });

  it("goes to the update page from the row menu", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete />);

    fireEvent.click(screen.getAllByRole("button", { name: /actions for DATABASE_URL/i })[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Update value" }));

    expect(nav.push).toHaveBeenCalledWith("/projects/p1/apps/a1/services/secrets/s1");
  });

  it("offers Delete only with secrets.delete", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite />);

    fireEvent.click(screen.getAllByRole("button", { name: /actions for DATABASE_URL/i })[0]);

    expect(screen.getByRole("menuitem", { name: "Update value" })).toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: "Delete" })).toBeNull();
  });

  it("shows the saved notice it is given", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete saved="API_KEY saved as v1." />);

    expect(screen.getByRole("status")).toHaveTextContent("API_KEY saved as v1.");
  });

  it("a reader without secrets.write or secrets.delete gets no buttons", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite={false} />);

    expect(screen.queryByRole("button", { name: /new secret/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /actions for/i })).toBeNull();
  });
});
