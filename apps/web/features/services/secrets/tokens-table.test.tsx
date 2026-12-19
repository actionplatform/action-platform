import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RuntimeTokenRow } from "@/lib/v1";
import { TokensTable } from "./tokens-table";

const query = vi.hoisted(() => ({ value: "" }));
const issueToken = vi.fn();
const revokeToken = vi.fn();
vi.mock("./actions", () => ({
  issueToken: (...args: unknown[]) => issueToken(...args),
  revokeToken: (...args: unknown[]) => revokeToken(...args),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(query.value) }));

const token: RuntimeTokenRow = {
  id: "t1",
  name: "laptop",
  scope: "dev",
  prefix: "apsr_ab12",
  created_by: null,
  created_at: "2026-12-01T00:00:00Z",
  last_used_at: "2026-12-02T00:00:00Z",
  last_address: "203.0.113.7",
  expires_at: null,
  allowed_cidrs: [],
  revoked_at: null,
};

describe("TokensTable", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
    query.value = "";
  });

  it("shows where a token was last used from", () => {
    render(<TokensTable projectId="p1" appId="a1" tokens={[token]} scopes={["dev"]} canManage apiUrl="https://platform.example.com" />);

    expect(screen.getAllByText(/203\.0\.113\.7/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("active").length).toBeGreaterThan(0);
  });

  it("issues a token with expiry and networks and shows it once with the API URL", async () => {
    issueToken.mockResolvedValue({ ok: true, data: { ...token, id: "t2", token: "apsr_secret" } });
    query.value = "new=1";
    render(<TokensTable projectId="p1" appId="a1" tokens={[]} scopes={["dev"]} canManage apiUrl="https://platform.example.com" />);

    fireEvent.change(screen.getByLabelText(/^Expires in days/), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText(/^Allowed networks/), { target: { value: "10.0.0.0/8\n192.168.0.0/16" } });
    fireEvent.click(screen.getByRole("button", { name: "Issue token" }));

    await waitFor(() => expect(issueToken).toHaveBeenCalledWith("p1", "a1", { scope: "dev", name: "", expires_in_days: 30, allowed_cidrs: ["10.0.0.0/8", "192.168.0.0/16"] }));
    expect(await screen.findByText(/AP_RUNTIME_TOKEN=apsr_secret/)).toBeInTheDocument();
    expect(screen.getByText(/AP_API_URL=https:\/\/platform\.example\.com/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByText(/apsr_secret/)).toBeNull();
  });

  it("opens no dialog unless the header asked for a new token", () => {
    render(<TokensTable projectId="p1" appId="a1" tokens={[]} scopes={["dev"]} canManage apiUrl="https://platform.example.com" />);

    expect(screen.queryByRole("button", { name: "Issue token" })).toBeNull();
  });

  it("revokes a token after confirming", async () => {
    revokeToken.mockResolvedValue({ ok: true, data: null });
    render(<TokensTable projectId="p1" appId="a1" tokens={[token]} scopes={["dev"]} canManage apiUrl="https://platform.example.com" />);

    fireEvent.click(screen.getAllByRole("button", { name: "Actions for laptop" })[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Revoke" }));
    fireEvent.click(screen.getByRole("button", { name: "Revoke token" }));

    await waitFor(() => expect(revokeToken).toHaveBeenCalledWith("p1", "a1", "t1"));
  });
});
