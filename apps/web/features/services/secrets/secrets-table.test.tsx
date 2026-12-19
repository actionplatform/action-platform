import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SecretRow } from "@/lib/v1";
import { SecretsTable } from "./secrets-table";

const retrySecret = vi.fn();
const removeSecret = vi.fn();
vi.mock("./actions", () => ({
  retrySecret: (...args: unknown[]) => retrySecret(...args),
  removeSecret: (...args: unknown[]) => removeSecret(...args),
}));
const nav = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));
const query = vi.hoisted(() => ({ value: "" }));
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/", useSearchParams: () => new URLSearchParams(query.value) }));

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

const many = (n: number): SecretRow[] => Array.from({ length: n }, (_, i) => ({ ...row, id: `s${i}`, name: `KEY_${String(i).padStart(2, "0")}`, scopes: [{ ...row.scopes[0], scope: i % 2 === 0 ? "dev" : "prod" }] }));

const settle = () => act(() => { vi.advanceTimersByTime(300); });

describe("SecretsTable", () => {
  beforeEach(() => vi.useFakeTimers());

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.clearAllMocks();
    query.value = "";
    window.history.replaceState(null, "", "/");
  });

  it("lists names and per-scope state, never a value", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete />);

    expect(screen.getAllByText("DATABASE_URL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("prod · failed").length).toBeGreaterThan(0);
    expect(screen.queryByRole("columnheader", { name: /value/i })).toBeNull();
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

  it("filters by name after the search settles and keeps the filter in the address", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={many(5)} canWrite />);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search secrets" }), { target: { value: "key_03" } });
    settle();

    expect(screen.getAllByText("KEY_03").length).toBeGreaterThan(0);
    expect(screen.queryByText("KEY_01")).toBeNull();
    expect(window.location.search).toBe("?q=key_03");
  });

  it("filters by scope", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={many(4)} canWrite />);

    fireEvent.click(screen.getByRole("combobox", { name: "Filter by scope" }));
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["All scopes", "dev", "prod"]);
    fireEvent.click(screen.getByRole("option", { name: "prod" }));
    settle();

    expect(screen.queryByText("KEY_00")).toBeNull();
    expect(screen.getAllByText("KEY_01").length).toBeGreaterThan(0);
    expect(window.location.search).toBe("?scope=prod");
  });

  it("says nothing matched and clears the filters", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={many(3)} canWrite />);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search secrets" }), { target: { value: "zzz" } });
    settle();

    expect(screen.getAllByText("No secrets found").length).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole("button", { name: "Clear filters" })[0]);
    settle();

    expect(screen.getAllByText("KEY_00").length).toBeGreaterThan(0);
  });

  it("shows the first scopes and the rest behind +N", () => {
    const wide: SecretRow = { ...row, scopes: ["a", "b", "c", "d"].map((scope) => ({ ...row.scopes[0], scope })) };
    render(<SecretsTable projectId="p1" appId="a1" secrets={[wide]} canWrite />);

    expect(screen.getAllByText("a · applied").length).toBeGreaterThan(0);
    expect(screen.getAllByText("b · applied").length).toBeGreaterThan(0);
    expect(screen.queryByText("c · applied")).toBeNull();
    expect(screen.getAllByLabelText("2 more scopes: c applied, d applied").length).toBeGreaterThan(0);
  });

  it("pages the list with the shared footer", () => {
    render(<SecretsTable projectId="p1" appId="a1" secrets={many(18)} canWrite />);

    expect(screen.getByText("1–10 of 18 secrets")).toBeInTheDocument();
    expect(screen.getByText("1 / 2")).toBeInTheDocument();
  });

  it("opens page 2 from the address", () => {
    query.value = "page=2";
    render(<SecretsTable projectId="p1" appId="a1" secrets={many(18)} canWrite />);

    expect(screen.getByText("11–18 of 18 secrets")).toBeInTheDocument();
  });

  it("keeps Delete apart from the other actions and applies a failed scope", () => {
    retrySecret.mockResolvedValue({ ok: true, data: row });
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete />);

    fireEvent.click(screen.getAllByRole("button", { name: /actions for DATABASE_URL/i })[0]);

    const menu = screen.getByRole("menu");

    expect(within(menu).getAllByRole("menuitem").map((i) => i.textContent)).toEqual(["Update value", "Manage scopes", "Apply to prod", "Delete"]);
    expect(within(menu).getByRole("separator")).toBeInTheDocument();

    fireEvent.click(within(menu).getByRole("menuitem", { name: "Apply to prod" }));

    expect(retrySecret).toHaveBeenCalledWith("p1", "a1", "s1", "prod");
  });

  it("confirms before deleting", () => {
    removeSecret.mockResolvedValue({ ok: true, data: null });
    render(<SecretsTable projectId="p1" appId="a1" secrets={[row]} canWrite canDelete />);

    fireEvent.click(screen.getAllByRole("button", { name: /actions for DATABASE_URL/i })[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Delete" }));

    expect(removeSecret).not.toHaveBeenCalled();
    expect(screen.getByText("Delete secret DATABASE_URL?")).toBeInTheDocument();
  });
});
