import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import { SessionTimeline } from "./session-timeline";
import { SessionsPanel } from "./sessions-panel";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const many = <T,>(n: number, make: (i: number) => T) => Array.from({ length: n }, (_, i) => make(i + 1));

afterEach(() => {
  cleanup();
  search = "";
});

describe("SessionsPanel", () => {
  const sessions = [
    ...many(2, (i) => ({ id: `a${i}`, title: `live-${i}`, status: "running", updated_at: "2026-12-01T00:00:00Z", closed_at: null, provider: "x", branch: null, actor_name: null })),
    ...many(14, (i) => ({ id: `p${i}`, title: `closed-${i}`, status: "done", updated_at: "2026-12-01T00:00:00Z", closed_at: null, provider: "x", branch: null, actor_name: null })),
  ] as unknown as AgentSession[];

  it("pages the past sessions and keeps the active ones whole", () => {
    render(<SessionsPanel sessions={sessions} base="/s" selected={null} />);

    expect(screen.getByText("live-2")).toBeInTheDocument();
    expect(screen.getByText("closed-10")).toBeInTheDocument();
    expect(screen.queryByText("closed-11")).toBeNull();
    expect(screen.getByText("1–10 of 14 sessions")).toBeInTheDocument();
  });

  it("reads the past page from the URL", () => {
    search = "past_page=2";
    render(<SessionsPanel sessions={sessions} base="/s" selected={null} />);

    expect(screen.getByText("closed-14")).toBeInTheDocument();
    expect(screen.queryByText("closed-1")).toBeNull();
  });
});

describe("SessionTimeline", () => {
  const events = many(26, (i) => ({ id: `e${i}`, kind: "note", title: `event-${i}`, status: null, url: null, detail: null, created_at: "2026-12-01T00:00:00Z" })) as unknown as AgentEvent[];

  it("pages the events", () => {
    search = "events_page=3";
    render(<SessionTimeline events={events} />);

    expect(screen.getByText("event-26")).toBeInTheDocument();
    expect(screen.getByText("21–26 of 26 events")).toBeInTheDocument();
  });

  it("clamps a page past the end", () => {
    search = "events_page=40";
    render(<SessionTimeline events={events} />);

    expect(screen.getByText("21–26 of 26 events")).toBeInTheDocument();
  });
});
