import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AgentSession } from "@/lib/api/agents";
import { SessionsPanel } from "./sessions-panel";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), push: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const many = <T,>(n: number, make: (i: number) => T) => Array.from({ length: n }, (_, i) => make(i + 1));

afterEach(() => {
  cleanup();
  search = "";
});

describe("SessionsPanel paging", () => {
  const sessions = [
    ...many(2, (i) => ({ id: `a${i}`, title: `live-${i}`, status: "running", updated_at: "2026-12-01T00:00:00Z", closed_at: null, provider: "x", branch: null, actor_name: null })),
    ...many(14, (i) => ({ id: `p${i}`, title: `closed-${i}`, status: "done", updated_at: "2026-12-01T00:00:00Z", closed_at: null, provider: "x", branch: null, actor_name: null })),
  ] as unknown as AgentSession[];

  const panel = (tab: "active" | "past") => <SessionsPanel sessions={sessions} base="/s" selected={null} tab={tab} onTab={vi.fn()} search="" onSearch={vi.fn()} />;

  it("keeps the active sessions whole", () => {
    render(panel("active"));

    expect(screen.getByText("live-2")).toBeInTheDocument();
    expect(screen.queryByText("closed-1")).toBeNull();
  });

  it("pages the past sessions", () => {
    render(panel("past"));

    expect(screen.getByText("closed-10")).toBeInTheDocument();
    expect(screen.queryByText("closed-11")).toBeNull();
    expect(screen.getByText("1–10 of 14 sessions")).toBeInTheDocument();
  });

  it("reads the past page from the URL", () => {
    search = "past_page=2";
    render(panel("past"));

    expect(screen.getByText("closed-14")).toBeInTheDocument();
    expect(screen.queryByText("closed-1")).toBeNull();
  });

  it("announces tab changes", () => {
    const onTab = vi.fn();
    render(<SessionsPanel sessions={sessions} base="/s" selected={null} tab="active" onTab={onTab} search="" onSearch={vi.fn()} />);

    fireEvent.click(screen.getByRole("tab", { name: /Past/ }));

    expect(onTab).toHaveBeenCalledWith("past");
  });
});
