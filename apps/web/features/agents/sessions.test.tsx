import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";

const actions = vi.hoisted(() => ({ createEntry: vi.fn(), changeEntry: vi.fn(), deleteEntry: vi.fn(), saveProposal: vi.fn(), discardProposal: vi.fn() }));
const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/features/context/actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/projects/p1/apps/a1/sessions", useSearchParams: () => new URLSearchParams() }));

import { SessionDetail, SessionsPanel } from ".";
import { kindLabel } from "./session-detail";

const session = (id: string, status: string, extra: Partial<AgentSession> = {}): AgentSession => ({
  id,
  project_id: "p1",
  app_id: "a1",
  actor_id: "u1",
  actor_name: "Ana",
  provider: "claude-code",
  model: null,
  issue: null,
  branch: `feature/${id}`,
  title: `Session ${id}`,
  status,
  summary: null,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  closed_at: null,
  ...extra,
});

const event = (id: string, kind: string, extra: Partial<AgentEvent> = {}): AgentEvent => ({
  id,
  session_id: "s2",
  actor_id: "u1",
  kind,
  title: `Event ${id}`,
  status: null,
  detail: null,
  url: null,
  created_at: "2026-01-01T00:00:00Z",
  ...extra,
});

const proposal = (id: string, sessionId: string) => ({ id, project_id: null, app_id: "a1", title: `Proposal ${id}`, body: "Keep **this**", tags: [], state: "proposed", session_id: sessionId, created_by: "u1", updated_by: "u1", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" });

const proposals = (canWrite: boolean): ContextProposals => ({ items: [proposal("e1", "s2"), proposal("e2", "other")], can_write: canWrite });

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(cleanup);

describe("SessionsPanel", () => {
  it("splits active and past sessions and links each to its timeline", () => {
    render(<SessionsPanel sessions={[session("s1", "running"), session("s2", "done"), session("s3", "waiting")]} base="/projects/p1/apps/a1/sessions" selected="s2" />);

    const active = screen.getByText("Active").closest("section")!;
    const past = screen.getByText("Past").closest("section")!;

    expect(within(active).getAllByRole("link")).toHaveLength(2);
    expect(within(past).getByRole("link")).toHaveAttribute("href", "/projects/p1/apps/a1/sessions?session=s2");
    expect(within(past).getByRole("link")).toHaveAttribute("aria-current", "true");
  });

  it("explains an app without sessions", () => {
    render(<SessionsPanel sessions={[]} base="/x" selected={null} />);

    expect(screen.getByText("No agent sessions yet")).toBeInTheDocument();
  });
});

describe("SessionDetail", () => {
  const closed = session("s2", "done", { summary: "Decided **x**", closed_at: "2026-01-02T00:00:00Z" });

  it("shows the summary and the timeline in order", () => {
    render(<SessionDetail projectId="p1" session={closed} events={[event("v1", "branch"), event("v2", "ci_run", { status: "failed", url: "https://ci.example/1" })]} proposals={proposals(false)} />);

    expect(screen.getByText("x").tagName).toBe("STRONG");
    const items = within(screen.getByRole("list", { name: "Timeline" })).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[1]).toHaveTextContent("CI run");
    expect(within(items[1]).getByRole("link")).toHaveAttribute("href", "https://ci.example/1");
  });

  it("shows only the session's proposal, read-only without app.flow", () => {
    render(<SessionDetail projectId="p1" session={closed} events={[]} proposals={proposals(false)} />);

    expect(screen.getByText("Proposal e1")).toBeInTheDocument();
    expect(screen.queryByText("Proposal e2")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Review Proposal e1" })).not.toBeInTheDocument();
  });

  it("saves the reviewed proposal with its edits", async () => {
    actions.saveProposal.mockResolvedValue({ ok: true, data: proposal("e1", "s2") });
    render(<SessionDetail projectId="p1" session={closed} events={[]} proposals={proposals(true)} />);

    fireEvent.click(screen.getByRole("button", { name: "Review Proposal e1" }));
    fireEvent.change(screen.getByDisplayValue("Proposal e1"), { target: { value: "Edited" } });
    fireEvent.click(screen.getByRole("button", { name: "Save to context" }));

    await vi.waitFor(() => expect(actions.saveProposal).toHaveBeenCalledWith("p1", "a1", "e1", { title: "Edited", body: "Keep **this**", tags: [] }));
    await vi.waitFor(() => expect(nav.refresh).toHaveBeenCalled());
  });

  it("discards the proposal after confirming", async () => {
    actions.discardProposal.mockResolvedValue({ ok: true, data: null });
    render(<SessionDetail projectId="p1" session={closed} events={[]} proposals={proposals(true)} />);

    fireEvent.click(screen.getByRole("button", { name: "Discard Proposal e1" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Discard" }));

    await vi.waitFor(() => expect(actions.discardProposal).toHaveBeenCalledWith("p1", "a1", "e1"));
  });

  it("names the known event kinds", () => {
    expect(kindLabel("pull_request")).toBe("Pull request");
    expect(kindLabel("something_new")).toBe("something new");
  });
});
