import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { ScopeHealthRow } from "@/lib/v1";
import { LiveHealthPanel } from "./health-panel";

const base = "/projects/p1/apps/a1";
const row = (name: string, state: string, checked: string | null = null): ScopeHealthRow => ({ name, state, configured: state !== "unknown" || checked !== null, checked_at: checked });

describe("LiveHealthPanel", () => {
  afterEach(cleanup);

  it("shows a badge for each state", () => {
    const at = new Date(Date.now() - 5 * 60_000).toISOString();
    render(<LiveHealthPanel rows={[row("prod", "healthy", at), row("staging", "degraded", at), row("dev", "down", at), row("sandbox", "unknown")]} base={base} />);
    expect(screen.getByText("Healthy")).toBeInTheDocument();
    expect(screen.getByText("Degraded")).toBeInTheDocument();
    expect(screen.getByText("Down")).toBeInTheDocument();
    expect(screen.getByText("Unknown")).toBeInTheDocument();
  });

  it("shows the time of the last check and a dash when there is none", () => {
    const at = new Date(Date.now() - 5 * 60_000).toISOString();
    render(<LiveHealthPanel rows={[row("prod", "healthy", at), row("sandbox", "unknown")]} base={base} />);
    const [prod, sandbox] = screen.getAllByRole("listitem");
    expect(within(prod).getByText("5 min ago")).toBeInTheDocument();
    expect(within(sandbox).getByText("—")).toBeInTheDocument();
  });

  it("links each badge to the scope's check", () => {
    render(<LiveHealthPanel rows={[row("prod", "healthy", "2026-01-01T00:00:00Z")]} base={base} />);
    expect(screen.getByRole("link", { name: "Health check of prod" })).toHaveAttribute("href", `${base}/scopes/prod`);
  });

  it("says when no scope is registered", () => {
    render(<LiveHealthPanel rows={[]} base={base} />);
    expect(screen.getByText("No scopes registered")).toBeInTheDocument();
  });
});
