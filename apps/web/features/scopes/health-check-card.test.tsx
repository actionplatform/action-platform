import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ScopeHealthRow } from "@/lib/v1";

const actions = vi.hoisted(() => ({ setHealthCheck: vi.fn(async () => ({ ok: true as const, data: null })) }));

vi.mock("./actions", () => actions);

import { HealthCheckCard } from "./health-check-card";

const none: ScopeHealthRow = { name: "prod", state: "unknown", configured: false };
const checked: ScopeHealthRow = { name: "prod", state: "down", configured: true, url: "https://api.example.com/health", status_code: 503, latency_ms: 40, detail: "answered 503", checked_at: "2026-01-01T00:00:00Z" };

afterEach(() => {
  cleanup();
  actions.setHealthCheck.mockClear();
});

describe("HealthCheckCard", () => {
  it("says the state stays unknown without a check", () => {
    render(<HealthCheckCard projectId="p1" appId="a1" health={none} canManage={false} />);
    expect(screen.getByText("Unknown")).toBeInTheDocument();
    expect(screen.getByText(/No health check declared/)).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  it("shows the last result with what answered", () => {
    render(<HealthCheckCard projectId="p1" appId="a1" health={checked} canManage={false} />);
    expect(screen.getByText("Down")).toBeInTheDocument();
    expect(screen.getByText(/answered 503 in 40 ms/)).toBeInTheDocument();
    expect(screen.getByText("https://api.example.com/health")).toBeInTheDocument();
  });

  it("lets a manager declare the URL", async () => {
    render(<HealthCheckCard projectId="p1" appId="a1" health={none} canManage />);
    const save = screen.getByRole("button", { name: /Save check/ });
    expect(save).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: " https://api.example.com/health " } });
    fireEvent.click(save);
    await waitFor(() => expect(actions.setHealthCheck).toHaveBeenCalledWith("p1", "a1", "prod", "https://api.example.com/health"));
  });

  it("lets a manager remove the check", async () => {
    render(<HealthCheckCard projectId="p1" appId="a1" health={checked} canManage />);
    fireEvent.click(screen.getByRole("button", { name: "Remove check" }));
    await waitFor(() => expect(actions.setHealthCheck).toHaveBeenCalledWith("p1", "a1", "prod", null));
  });

  it("shows the refusal of the API", async () => {
    actions.setHealthCheck.mockResolvedValueOnce({ ok: false as never, error: "health check url must be an http or https URL" } as never);
    render(<HealthCheckCard projectId="p1" appId="a1" health={none} canManage />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "ftp://x" } });
    fireEvent.click(screen.getByRole("button", { name: /Save check/ }));
    expect(await screen.findByText("health check url must be an http or https URL")).toBeInTheDocument();
  });
});
