import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RAIL_COOKIE, railFromCookie } from "@/lib/rail";
import { ScopeProvider } from "./scope";
import { Sidebar } from "./sidebar";

const nav = vi.hoisted(() => ({ pathname: "/dashboard" }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), usePathname: () => nav.pathname }));
vi.mock("@/app/(app)/actions", () => ({ switchOrganization: vi.fn() }));
vi.mock("@/lib/auth-actions", () => ({ signOut: vi.fn() }));

const org = { id: "o1", name: "Acme", slug: "acme" };

function renderRail(defaultExpanded = false, pathname = "/dashboard") {
  nav.pathname = pathname;
  render(
    <>
      <input aria-label="Search" />
      <ScopeProvider>
        <Sidebar versions={<span>web 1</span>} user={{ name: "Ana Souza", email: "ana@example.com" }} org={org} orgs={[org]} defaultExpanded={defaultExpanded} grants={{ "org.manage": true, "connect.manage": true, "settings.manage": true }} />
      </ScopeProvider>
    </>,
  );
}

const rail = () => screen.getAllByRole("navigation", { name: "Main" })[0];
const stored = () => document.cookie.split("; ").find((c) => c.startsWith(`${RAIL_COOKIE}=`));

describe("Rail collapse", () => {
  beforeEach(() => {
    document.cookie = `${RAIL_COOKIE}=; max-age=0; path=/`;
  });
  afterEach(cleanup);

  it("starts collapsed with an Expand menu button", () => {
    renderRail();
    const toggle = screen.getByRole("button", { name: "Expand menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(within(rail()).queryByText("Dashboard")).toBeNull();
  });

  it("starts expanded from the server value", () => {
    renderRail(true);
    expect(screen.getByRole("button", { name: "Collapse menu" })).toHaveAttribute("aria-expanded", "true");
    expect(within(rail()).getByRole("link", { name: "Dashboard" })).toHaveTextContent("Dashboard");
    expect(screen.getByRole("button", { name: /Acme/ })).toHaveTextContent("Acme");
    expect(screen.getByRole("button", { name: "Account: Ana Souza" })).toHaveTextContent("Ana Souza");
  });

  it("toggles on click and stores the choice in a cookie", () => {
    renderRail();
    fireEvent.click(screen.getByRole("button", { name: "Expand menu" }));
    expect(screen.getByRole("button", { name: "Collapse menu" })).toHaveAttribute("aria-expanded", "true");
    expect(stored()).toBe(`${RAIL_COOKIE}=expanded`);
    fireEvent.click(screen.getByRole("button", { name: "Collapse menu" }));
    expect(screen.getByRole("button", { name: "Expand menu" })).toBeInTheDocument();
    expect(stored()).toBe(`${RAIL_COOKIE}=collapsed`);
  });

  it("reads the cookie value", () => {
    expect(railFromCookie("expanded")).toBe(true);
    expect(railFromCookie("collapsed")).toBe(false);
    expect(railFromCookie(undefined)).toBe(false);
  });

  it("shows the section groups when expanded", () => {
    renderRail(true);
    expect(within(rail()).getAllByRole("group").map((g) => g.getAttribute("aria-label"))).toEqual(["Workspace", "Governance", "Organization"]);
  });

  it("keeps the section panel beside an expanded rail", () => {
    renderRail(true, "/connect/git");
    expect(screen.getByRole("complementary", { name: "Connect pages" })).toBeInTheDocument();
  });

  it("toggles with the [ shortcut", () => {
    renderRail();
    act(() => { fireEvent.keyDown(document.body, { key: "[" }); });
    expect(screen.getByRole("button", { name: "Collapse menu" })).toBeInTheDocument();
    expect(stored()).toBe(`${RAIL_COOKIE}=expanded`);
  });

  it("ignores the shortcut while typing in a field", () => {
    renderRail();
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Search" }), { key: "[" });
    expect(screen.getByRole("button", { name: "Expand menu" })).toBeInTheDocument();
    expect(stored()).toBeUndefined();
  });

  it("ignores the shortcut with a modifier", () => {
    renderRail();
    fireEvent.keyDown(document.body, { key: "[", metaKey: true });
    expect(screen.getByRole("button", { name: "Expand menu" })).toBeInTheDocument();
  });

  it("labels every collapsed icon and shows a tooltip on hover and focus", () => {
    renderRail();
    const projects = within(rail()).getByRole("link", { name: "Projects" });
    fireEvent.mouseEnter(projects);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Projects");
    fireEvent.mouseLeave(projects);
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.focus(within(rail()).getByRole("link", { name: "Settings" }));
    expect(screen.getByRole("tooltip")).toHaveTextContent("Settings");
  });

  it("shows the shortcut in the toggle tooltip", () => {
    renderRail();
    const toggle = screen.getByRole("button", { name: "Expand menu" });
    expect(toggle).toHaveAttribute("aria-keyshortcuts", "[");
    fireEvent.focus(toggle);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Expand menu[");
  });
});
