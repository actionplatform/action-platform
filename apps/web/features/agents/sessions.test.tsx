import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";

const actions = vi.hoisted(() => ({ createEntry: vi.fn(), changeEntry: vi.fn(), deleteEntry: vi.fn(), saveProposal: vi.fn(), discardProposal: vi.fn() }));
const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn(), back: vi.fn() }));

vi.mock("@/features/context/actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/projects/p1/apps/a1/sessions", useSearchParams: () => new URLSearchParams() }));

import { SessionDetail, SessionsView } from ".";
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

class FakeSource {
  static made: FakeSource[] = [];
  static CLOSED = 2;

  readyState = 0;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(public url: string) {
    FakeSource.made.push(this);
  }

  addEventListener() {}

  close() {
    this.readyState = FakeSource.CLOSED;
  }
}

const base = "/projects/p1/apps/a1/sessions";

type ViewProps = Partial<Parameters<typeof SessionsView>[0]>;

const view = (sessions: AgentSession[], extra: ViewProps = {}) => (
  <SessionsView projectId="p1" appId="a1" base={base} sessions={sessions} selected={null} explicit={false} events={[]} eventsFailed={false} proposals={proposals(false)} repo={null} {...extra} />
);

beforeEach(() => {
  vi.clearAllMocks();
  FakeSource.made = [];
  vi.stubGlobal("EventSource", FakeSource);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("SessionsView", () => {
  const list = [session("s1", "running"), session("s2", "done"), session("s3", "waiting")];

  it("shows the empty states for no sessions", () => {
    render(view([]));

    expect(screen.getByText("No active sessions")).toBeInTheDocument();
    expect(screen.getByText("Running sessions will appear here.")).toBeInTheDocument();
    expect(screen.getByText("Select a session")).toBeInTheDocument();
    expect(screen.getByText("Choose a session to view its activity.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Past/ }));

    expect(screen.getByText("No past sessions")).toBeInTheDocument();
    expect(screen.getByText("Completed sessions will appear here.")).toBeInTheDocument();
  });

  it("splits active and past with counters and links each item", () => {
    render(view(list, { selected: "s1" }));

    expect(screen.getByRole("tab", { name: /Active/ })).toHaveTextContent("2");
    expect(screen.getByRole("tab", { name: /Past/ })).toHaveTextContent("1");

    const links = within(screen.getByRole("list", { name: "Active sessions" })).getAllByRole("link");

    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute("href", `${base}?session=s1`);
    expect(links[0]).toHaveAttribute("aria-current", "true");

    fireEvent.click(screen.getByRole("tab", { name: /Past/ }));

    expect(within(screen.getByRole("list", { name: "Past sessions" })).getByRole("link")).toHaveAttribute("href", `${base}?session=s2`);
  });

  it("opens on the tab of a deep linked past session", () => {
    render(view(list, { selected: "s2", explicit: true }));

    expect(screen.getByRole("tab", { name: /Past/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("heading", { level: 2, name: "Session s2" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Session s2/ })).toHaveAttribute("aria-current", "true");
  });

  it("keeps the selection while the active session closes and moves its tab", () => {
    const { rerender } = render(view(list, { selected: "s1" }));

    expect(screen.getByRole("tab", { name: /Active/ })).toHaveAttribute("aria-selected", "true");

    rerender(view([session("s1", "done"), session("s2", "done"), session("s3", "waiting")], { selected: "s1" }));

    expect(screen.getByRole("heading", { level: 2, name: "Session s1" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Past/ })).toHaveAttribute("aria-selected", "true");
  });

  it("marks the detail busy while switching and clears it on arrival", () => {
    const { rerender } = render(view(list, { selected: "s1" }));

    fireEvent.click(screen.getByRole("link", { name: /Session s3/ }));

    expect(screen.getByRole("link", { name: /Session s3/ })).toHaveAttribute("aria-current", "true");
    expect(screen.getByRole("region", { name: "Session" })).toHaveAttribute("aria-busy", "true");

    rerender(view(list, { selected: "s3" }));

    expect(screen.getByRole("region", { name: "Session" })).not.toHaveAttribute("aria-busy");
  });

  it("filters by search, clears it and explains an empty result", () => {
    render(view(list, { selected: "s1" }));

    const box = screen.getByPlaceholderText("Search sessions...");

    fireEvent.change(box, { target: { value: "s3" } });

    expect(screen.getAllByRole("link")).toHaveLength(1);

    fireEvent.change(box, { target: { value: "zzz" } });

    expect(screen.getByText("No sessions found")).toBeInTheDocument();
    expect(screen.getByText("Try a different search.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));

    expect(screen.getAllByRole("link")).toHaveLength(2);
  });

  it("keeps long titles clamped with the full text as tooltip", () => {
    const title = "A very long session title ".repeat(12).trim();
    render(view([session("s1", "running", { title })], { selected: "s1" }));

    const row = screen.getAllByText(title).find((el) => el.getAttribute("title") === title && el.className.includes("line-clamp-2"));

    expect(row).toBeDefined();
  });

  it("pages many sessions", () => {
    const many = Array.from({ length: 14 }, (_, i) => session(`p${i + 1}`, "done", { title: `closed-${i + 1}` }));
    render(view(many));

    fireEvent.click(screen.getByRole("tab", { name: /Past/ }));

    expect(screen.getByText("closed-10")).toBeInTheDocument();
    expect(screen.queryByText("closed-11")).toBeNull();
    expect(screen.getByText("1–10 of 14 sessions")).toBeInTheDocument();
  });

  it("returns to the list from the detail on small screens", () => {
    render(view(list, { selected: "s1", explicit: true }));

    fireEvent.click(screen.getByRole("link", { name: /Session s1/ }));
    fireEvent.click(screen.getByRole("button", { name: "Back to sessions" }));

    expect(nav.back).toHaveBeenCalled();
  });

  it("shows Live only while the stream is connected and keeps the selection on new events", () => {
    const first = [event("v1", "branch_created")];
    const { rerender } = render(view(list, { selected: "s1", events: first }));

    expect(screen.queryByText("Live")).toBeNull();

    act(() => {
      FakeSource.made[0].onopen?.();
    });

    expect(screen.getByText("Live")).toBeInTheDocument();

    rerender(view(list, { selected: "s1", events: [...first, event("v2", "commit", { created_at: "2026-01-01T00:01:00Z" })] }));

    expect(screen.getByText("Event v2")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "Session s1" })).toBeInTheDocument();

    act(() => {
      FakeSource.made[0].onerror?.();
    });

    expect(screen.queryByText("Live")).toBeNull();
  });

  it("offers a retry when the activity fails to load", () => {
    render(view(list, { selected: "s1", eventsFailed: true }));

    fireEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "Retry" }));

    expect(nav.refresh).toHaveBeenCalled();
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
    expect(within(items[1]).getByRole("link", { name: /View run/ })).toHaveAttribute("href", "https://ci.example/1");
    expect(within(items[1]).getByText("Failed")).toBeInTheDocument();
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

  it("shows every field of the session, the empty activity and the branch copy feedback", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<SessionDetail projectId="p1" session={session("s2", "done", { model: "opus", issue: "42", summary: null, closed_at: "2026-01-02T00:00:00Z" })} events={[]} proposals={proposals(false)} repo="https://github.com/acme/app" />);

    expect(screen.getByText("claude-code")).toBeInTheDocument();
    expect(screen.getByText("opus")).toBeInTheDocument();
    expect(screen.getByText("Ana")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Issue 42" })).toHaveAttribute("href", "https://github.com/acme/app/issues/42");
    expect(screen.getByRole("link", { name: "Open branch in repository" })).toHaveAttribute("href", "https://github.com/acme/app/tree/feature/s2");
    expect(screen.getByText("No activity yet")).toBeInTheDocument();
    expect(screen.getByText("Events will appear as the session progresses.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Copy branch name" }));

    await vi.waitFor(() => expect(screen.getByRole("button", { name: "Branch copied" })).toBeInTheDocument());
    expect(writeText).toHaveBeenCalledWith("feature/s2");
  });

  it("names the known event kinds", () => {
    expect(kindLabel("pull_request")).toBe("Pull request");
    expect(kindLabel("branch_created")).toBe("Branch created");
    expect(kindLabel("something_new")).toBe("something new");
  });
});
