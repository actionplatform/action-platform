import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OrgPanel } from "./org-panel";
import { OrgSwitcher } from "./org-switcher";
import { ScopeProvider, useScope } from "./scope";

const nav = vi.hoisted(() => ({ pathname: "/dashboard", router: { push: vi.fn(), refresh: vi.fn() } }));
const switchOrganization = vi.hoisted(() => vi.fn<(id: string) => Promise<void>>(async () => {}));
vi.mock("next/navigation", () => ({ useRouter: () => nav.router, usePathname: () => nav.pathname }));
vi.mock("@/app/(app)/actions", () => ({ switchOrganization }));

const orgs = [
  { id: "o2", name: "Globex", slug: "globex-team" },
  { id: "o1", name: "Acme", slug: "acme" },
  { id: "o3", name: "Initech", slug: "initech" },
];

function Switching() {
  const { switchingTo } = useScope();
  return <span data-testid="switching">{switchingTo ?? "none"}</span>;
}

function renderPanel(onClose = vi.fn(), onSwitched = vi.fn()) {
  const view = render(<ScopeProvider><OrgPanel org={orgs[1]} orgs={orgs} open onClose={onClose} onSwitched={onSwitched} /><Switching /></ScopeProvider>);
  return { ...view, onClose, onSwitched };
}

describe("OrgPanel", () => {
  beforeEach(() => { nav.router.push.mockClear(); nav.router.refresh.mockClear(); switchOrganization.mockReset(); switchOrganization.mockResolvedValue(undefined); });
  afterEach(cleanup);

  it("lists organizations alphabetically, marks the active one and focuses the search", () => {
    renderPanel();
    const names = within(screen.getByRole("list", { name: "Organizations" })).getAllByRole("button").map((b) => b.textContent);
    expect(names).toEqual(["ACAcme", "GLGlobex", "INInitech"]);
    expect(screen.getByRole("button", { name: /Acme/ })).toHaveAttribute("aria-current", "true");
    expect(screen.getByRole("searchbox")).toHaveFocus();
  });

  it("filters by name or slug and shows an empty state", () => {
    renderPanel();
    const search = screen.getByRole("searchbox");
    fireEvent.change(search, { target: { value: "GLOBEX" } });
    expect(screen.getAllByRole("button", { name: /Globex/ })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /Acme/ })).toBeNull();
    fireEvent.change(search, { target: { value: "zzz" } });
    expect(screen.getByText("No organizations found")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect(screen.getByRole("button", { name: /Acme/ })).toBeInTheDocument();
  });

  it("moves focus with the arrow keys and closes on Escape", () => {
    const { onClose } = renderPanel();
    const search = screen.getByRole("searchbox");
    fireEvent.keyDown(search, { key: "ArrowDown" });
    expect(screen.getByRole("button", { name: /Acme/ })).toHaveFocus();
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowDown" });
    expect(screen.getByRole("button", { name: /Globex/ })).toHaveFocus();
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowUp" });
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowUp" });
    expect(search).toHaveFocus();
    fireEvent.keyDown(search, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("only closes when the active organization is chosen", () => {
    const { onClose } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Acme/ }));
    expect(onClose).toHaveBeenCalled();
    expect(switchOrganization).not.toHaveBeenCalled();
  });

  it("keeps the dashboard, marks the switch and returns to the menu on success", async () => {
    nav.pathname = "/dashboard";
    const { onClose, onSwitched } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    expect(screen.getByTestId("switching")).toHaveTextContent("o2");
    await waitFor(() => expect(nav.router.push).toHaveBeenCalledWith("/dashboard"));
    expect(switchOrganization).toHaveBeenCalledWith("o2");
    expect(nav.router.refresh).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
    expect(onSwitched).toHaveBeenCalled();
  });

  it("goes to projects from any other page", async () => {
    nav.pathname = "/projects/p1/apps/a1";
    renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    await waitFor(() => expect(nav.router.push).toHaveBeenCalledWith("/projects"));
  });

  it("ignores a second click while switching", async () => {
    renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    fireEvent.click(screen.getByRole("button", { name: /Initech/ }));
    await waitFor(() => expect(nav.router.push).toHaveBeenCalled());
    expect(switchOrganization).toHaveBeenCalledTimes(1);
  });

  it("keeps the panel open, clears the switch and allows a retry when the switch fails", async () => {
    switchOrganization.mockRejectedValueOnce(new Error("boom"));
    const { onClose } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not switch organization");
    expect(screen.getByTestId("switching")).toHaveTextContent("none");
    expect(onClose).not.toHaveBeenCalled();
    expect(nav.router.push).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    await waitFor(() => expect(nav.router.push).toHaveBeenCalled());
  });

  it("clears the switch once the layout renders the chosen workspace", () => {
    const { rerender } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: /Globex/ }));
    rerender(<ScopeProvider><OrgPanel org={orgs[0]} orgs={orgs} open onClose={vi.fn()} /><Switching /></ScopeProvider>);
    expect(screen.getByTestId("switching")).toHaveTextContent("none");
  });

  it("opens the new organization form", () => {
    const { onClose } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "New organization" }));
    expect(nav.router.push).toHaveBeenCalledWith("/orgs/new");
    expect(onClose).toHaveBeenCalled();
  });
});

describe("OrgSwitcher", () => {
  afterEach(cleanup);

  it("shows the active organization on one line and opens the panel", () => {
    const onOpen = vi.fn();
    render(<OrgSwitcher org={orgs[1]} onOpen={onOpen} />);
    fireEvent.click(screen.getByRole("button", { name: /Acme/ }));
    expect(onOpen).toHaveBeenCalled();
    expect(screen.queryByText("acme")).toBeNull();
  });

  it("opens from the avatar when compact", () => {
    const onOpen = vi.fn();
    render(<OrgSwitcher org={orgs[1]} onOpen={onOpen} compact />);
    fireEvent.click(screen.getByRole("button", { name: "Organization: Acme" }));
    expect(onOpen).toHaveBeenCalled();
  });
});
