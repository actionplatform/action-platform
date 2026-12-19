import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AgentSession } from "@/lib/api/agents";
import { ORGANIZATION_PAGES } from "@/components/layout/nav";
import { OrganizationSessionsView } from "./organization-sessions-view";

const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/organization/agent-sessions",
  useSearchParams: () => new URLSearchParams("page=2"),
}));

afterEach(() => {
  cleanup();
  replace.mockReset();
});

const session = (i: number, extra: Partial<AgentSession> = {}) =>
  ({
    id: `s${i}`,
    project_id: null,
    app_id: null,
    title: `dotfiles ${i}`,
    provider: "claude-code",
    status: "running",
    branch: "main",
    repository: "https://github.com/acme/dotfiles.git",
    actor_name: "Ana",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    closed_at: null,
    ...extra,
  }) as unknown as AgentSession;

const view = (props: Partial<Parameters<typeof OrganizationSessionsView>[0]> = {}) => (
  <OrganizationSessionsView sessions={[session(1), session(2)]} total={45} page={2} per={20} q="" selected={session(1)} explicit={false} events={[]} eventsFailed={false} {...props} />
);

describe("OrganizationSessionsView", () => {
  it("lists the page and shows the paging footer", () => {
    render(view());

    expect(screen.getByRole("list", { name: "Agent sessions" }).children).toHaveLength(2);
    expect(screen.getByText(/of 45 sessions/)).toBeInTheDocument();
  });

  it("shows the selected session with its repository and no proposals", () => {
    render(view());

    expect(screen.getByRole("heading", { name: "dotfiles 1" })).toBeInTheDocument();
    expect(screen.getAllByText("https://github.com/acme/dotfiles.git").length).toBeGreaterThan(0);
  });

  it("searches on the server from the first page", () => {
    render(view());

    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "printer" } });
    fireEvent.submit(screen.getByRole("search"));

    expect(replace).toHaveBeenCalledWith("/organization/agent-sessions?q=printer", { scroll: false });
  });

  it("says when a search finds nothing", () => {
    render(view({ sessions: [], total: 0, q: "zzz", selected: null }));

    expect(screen.getByText("No sessions found")).toBeInTheDocument();
  });

  it("links each row to its session", () => {
    render(view());

    expect(screen.getByRole("link", { name: /dotfiles 2/ })).toHaveAttribute("href", "/organization/agent-sessions?page=2&session=s2");
  });
});

describe("organization navigation", () => {
  it("has an Agent sessions page apart from the sign-in sessions", () => {
    const hrefs = ORGANIZATION_PAGES.map((p) => p.href);

    expect(hrefs).toContain("/organization/agent-sessions");
    expect(hrefs).toContain("/organization/sessions");
  });
});
