import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SecretAccessRow } from "@/lib/v1";
import { AccessLogTable } from "./access-log-table";
import { filterLog } from "./catalog";

const nav = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

const entry = (over: Partial<SecretAccessRow>): SecretAccessRow => ({ id: "l1", secret_id: "s1", name: "DATABASE_URL", scope: "prod", action: "created", outcome: "ok", version: 1, actor_id: "u1", detail: "", created_at: "2026-12-01T00:00:00Z", ...over });
const ROWS = [entry({ id: "a" }), entry({ id: "b", name: "API_KEY", action: "updated", outcome: "failed", detail: "denied", scope: "dev" })];

const settle = () => act(() => { vi.advanceTimersByTime(300); });

describe("filterLog", () => {
  it("matches the secret, scope or action and the status", () => {
    expect(filterLog(ROWS, "api", "").map((r) => r.id)).toEqual(["b"]);
    expect(filterLog(ROWS, "prod", "").map((r) => r.id)).toEqual(["a"]);
    expect(filterLog(ROWS, "", "failed").map((r) => r.id)).toEqual(["b"]);
    expect(filterLog(ROWS, "", "ok").map((r) => r.id)).toEqual(["a"]);
  });
});

describe("AccessLogTable", () => {
  beforeEach(() => vi.useFakeTimers());

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    window.history.replaceState(null, "", "/");
  });

  it("shows when, actor, action, resource, scope and status", () => {
    render(<AccessLogTable rows={ROWS} />);

    for (const heading of ["Date", "Actor", "Action", "Resource", "Scope", "Status"]) expect(screen.getByRole("columnheader", { name: heading })).toBeInTheDocument();

    expect(screen.getAllByText("DATABASE_URL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("failed").length).toBeGreaterThan(0);
  });

  it("filters by status", () => {
    render(<AccessLogTable rows={ROWS} />);

    fireEvent.click(screen.getByRole("combobox", { name: "Filter by status" }));
    fireEvent.click(screen.getByRole("option", { name: "Failed" }));
    settle();

    expect(screen.queryByText("DATABASE_URL")).toBeNull();
    expect(screen.getAllByText("API_KEY").length).toBeGreaterThan(0);
  });

  it("shows an empty state without fake records", () => {
    render(<AccessLogTable rows={[]} />);

    expect(screen.getAllByText("Nothing written yet").length).toBeGreaterThan(0);
    expect(screen.queryByRole("searchbox")).toBeNull();
  });
});
