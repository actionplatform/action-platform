import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const actions = vi.hoisted(() => ({ createScope: vi.fn(), updateScope: vi.fn() }));
const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import { ScopeForm } from "./scope-form";

const vocabulary = { kinds: ["web", "job", "worker", "static", "library"], criticalities: ["test", "low", "medium", "high", "critical"] };

afterEach(cleanup);

describe("ScopeForm", () => {
  it("starts a new scope on the kind of the app's project type", () => {
    render(<ScopeForm projectId="p1" appId="a1" base="/b" vocabulary={{ ...vocabulary, default_kind: "library" }} canEdit canManage />);
    expect(screen.getAllByText("library").length).toBeGreaterThan(0);
    expect(screen.queryAllByText("web")).toHaveLength(0);
  });

  it("keeps the kind of the scope being edited", () => {
    const scope = { id: "s1", name: "prod", kind: "worker", criticality: "high", created_at: "2026-01-01T00:00:00Z" };
    render(<ScopeForm projectId="p1" appId="a1" base="/b" vocabulary={{ ...vocabulary, default_kind: "library" }} scope={scope} canEdit canManage />);
    expect(screen.getAllByText("worker").length).toBeGreaterThan(0);
    expect(screen.queryAllByText("library")).toHaveLength(0);
  });

  it("shows the criticality without letting a role below maintainer change it", () => {
    const scope = { id: "s1", name: "prod", kind: "web", criticality: "high", created_at: "2026-01-01T00:00:00Z" };
    render(<ScopeForm projectId="p1" appId="a1" base="/b" vocabulary={{ ...vocabulary, default_kind: "web" }} scope={scope} canEdit canManage={false} />);
    expect(screen.queryByRole("radiogroup", { name: "Criticality" })).toBeNull();
    expect(screen.getAllByText("High").length).toBeGreaterThan(0);
  });
});
