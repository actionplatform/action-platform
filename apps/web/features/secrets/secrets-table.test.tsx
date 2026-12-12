import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SecretRow } from "@/lib/v1";
import { SecretsTable } from "./secrets-table";

const writeSecret = vi.fn();
const retrySecret = vi.fn();
const removeSecret = vi.fn();
vi.mock("./actions", () => ({
  writeSecret: (...args: unknown[]) => writeSecret(...args),
  retrySecret: (...args: unknown[]) => retrySecret(...args),
  removeSecret: (...args: unknown[]) => removeSecret(...args),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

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
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} scopes={["dev", "prod"]} canManage />);

    expect(screen.getAllByText("DATABASE_URL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("prod · failed").length).toBeGreaterThan(0);
    expect(screen.queryByRole("columnheader", { name: /value/i })).toBeNull();
  });

  it("creates a secret with its value and scopes through the action", async () => {
    writeSecret.mockResolvedValue({ ok: true, data: { ...row, id: "s2", name: "API_KEY", version: 1, scopes: [row.scopes[0]] } });
    render(<SecretsTable projectId="p1" appId="a1" secrets={[]} scopes={["dev", "prod"]} canManage />);

    fireEvent.click(screen.getByRole("button", { name: /new secret/i }));
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "API_KEY" } });
    fireEvent.change(screen.getByLabelText(/^Value/), { target: { value: "s3cr3t" } });
    fireEvent.click(screen.getByLabelText("dev"));
    fireEvent.click(screen.getByRole("button", { name: "Create secret" }));

    await waitFor(() => expect(writeSecret).toHaveBeenCalledWith("p1", "a1", { id: null, name: "API_KEY", value: "s3cr3t", scopes: ["dev"] }));
    expect(await screen.findByText("API_KEY saved as v1.")).toBeInTheDocument();
  });

  it("a reader without secrets.manage gets no buttons", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} scopes={["dev"]} canManage={false} />);

    expect(screen.queryByRole("button", { name: /new secret/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /actions for/i })).toBeNull();
  });
});
