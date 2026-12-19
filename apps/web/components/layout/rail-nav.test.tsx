import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Grants } from "@/lib/permissions";
import { BottomNav } from "./bottom-nav";
import { ScopeProvider } from "./scope";
import { Sidebar } from "./sidebar";

const nav = vi.hoisted(() => ({ pathname: "/dashboard" }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), usePathname: () => nav.pathname }));
vi.mock("@/app/(app)/actions", () => ({ switchOrganization: vi.fn() }));
vi.mock("@/lib/auth-actions", () => ({ signOut: vi.fn() }));

const org = { id: "o1", name: "Acme", slug: "acme" };

function renderAt(pathname: string, counts: Record<string, number> = {}, grants: Partial<Grants> = { "org.manage": true, "connect.manage": true, "settings.manage": true }) {
  nav.pathname = pathname;
  render(
    <ScopeProvider>
      <Sidebar versions={<span>web 1</span>} user={{ name: "Ana Souza", email: "ana@example.com" }} org={org} orgs={[org]} counts={counts} grants={grants} />
    </ScopeProvider>,
  );
  return within(screen.getAllByRole("navigation", { name: "Main" })[0]);
}

describe("Rail", () => {
  afterEach(cleanup);

  it("has one labelled button per destination", () => {
    const rail = renderAt("/dashboard");
    expect(rail.getAllByRole("link").map((a) => [a.getAttribute("aria-label"), a.getAttribute("href")])).toEqual([
      ["Dashboard", "/dashboard"],
      ["Projects", "/projects"],
      ["Live", "/live"],
      ["Templates", "/templates"],
      ["Registry", "/hub"],
      ["Approvals", "/approvals"],
      ["Policies", "/policies"],
      ["Calendar", "/calendar"],
      ["Team", "/organization"],
      ["Connect", "/connect"],
      ["Settings", "/settings"],
    ]);
  });

  it("hides Connect and Settings from an admin", () => {
    const rail = renderAt("/dashboard", {}, { "org.manage": true, "connect.manage": false, "settings.manage": false });
    expect(rail.queryByRole("link", { name: "Connect" })).toBeNull();
    expect(rail.getByRole("link", { name: "Team" })).toBeInTheDocument();
    expect(rail.queryByRole("link", { name: "Settings" })).toBeNull();
  });

  it("shows how many approvals wait for the caller on Approvals", () => {
    const rail = renderAt("/dashboard", { "/approvals": 3 });
    const link = rail.getByRole("link", { name: "Approvals, 3 waiting" });
    expect(link).toHaveTextContent("3");
    cleanup();
    expect(renderAt("/dashboard", { "/approvals": 0 }).getByRole("link", { name: "Approvals" })).not.toHaveTextContent(/\d/);
  });

  it("marks only the destination of the route as current", () => {
    const rail = renderAt("/projects/p1/apps/a1");
    expect(rail.getAllByRole("link").filter((a) => a.getAttribute("aria-current") === "page").map((a) => a.getAttribute("aria-label"))).toEqual(["Projects"]);
  });

  it("has no Admin destination; plugins live under Connect", () => {
    const rail = renderAt("/dashboard");
    expect(rail.queryByRole("link", { name: "Admin" })).toBeNull();
    expect(rail.getByRole("link", { name: "Connect" })).toHaveAttribute("href", "/connect");
  });

  it("opens the Connect panel on a deep link and highlights the sub-page", () => {
    const rail = renderAt("/connect/cloud");
    expect(rail.getByRole("link", { name: "Connect" })).toHaveAttribute("aria-current", "page");
    const panel = within(screen.getByRole("complementary", { name: "Connect pages" }));
    expect(panel.getAllByRole("link").map((a) => a.textContent)).toEqual(["Git", "Pipelines", "Cloud", "Secrets"]);
    expect(panel.getByRole("link", { name: "Cloud" })).toHaveAttribute("aria-current", "page");
    expect(panel.getByRole("link", { name: "Git" })).not.toHaveAttribute("aria-current");
  });

  it("opens the Live panel with its three sub pages", () => {
    renderAt("/live/machines", {}, { "project.manage": true });
    const panel = within(screen.getByRole("complementary", { name: "Live pages" }));
    expect(panel.getAllByRole("link").map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Tasks", "/live/tasks"],
      ["Routines", "/live/routines"],
      ["Machines", "/live/machines"],
    ]);
    expect(panel.getByRole("link", { name: "Machines" })).toHaveAttribute("aria-current", "page");
    cleanup();
    renderAt("/live/machines", {}, {});
    expect(within(screen.getByRole("complementary", { name: "Live pages" })).getAllByRole("link")).toHaveLength(3);
  });

  it("shows how many tasks run on Live", () => {
    const rail = renderAt("/dashboard", { "/live": 3 });
    expect(rail.getByRole("link", { name: "Live, 3 running" })).toHaveTextContent("3");
    cleanup();
    expect(renderAt("/dashboard", { "/live": 120 }).getByRole("link", { name: "Live, 99+ running" })).toHaveTextContent("99+");
  });

  it("opens the Team panel with its own pages", () => {
    renderAt("/organization/teams");
    const panel = within(screen.getByRole("complementary", { name: "Team pages" }));
    expect(panel.getAllByRole("link").map((a) => a.textContent)).toEqual(["Members", "Teams", "Access", "Agent sessions", "Sessions"]);
    expect(panel.getByRole("link", { name: "Teams" })).toHaveAttribute("aria-current", "page");
  });

  it.each(["/dashboard", "/projects", "/templates", "/settings"])("has no panel on %s", (path) => {
    renderAt(path);
    expect(screen.queryByRole("complementary")).toBeNull();
    expect(document.querySelector("aside[aria-hidden='true']")).toBeInTheDocument();
  });

  it("puts the rail before the panel in tab order", () => {
    renderAt("/connect/git");
    const links = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(links.indexOf("/settings")).toBeLessThan(links.indexOf("/connect/git"));
  });

  it("opens the account menu and closes it on Escape", () => {
    renderAt("/dashboard");
    const trigger = screen.getByRole("button", { name: "Account: Ana Souza" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(trigger);
    expect(screen.getByRole("link", { name: /Connected apps/ })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("link", { name: /Connected apps/ })).toBeNull();
  });
});

describe("Mobile drawer", () => {
  afterEach(cleanup);

  it("lists the pages of a destination only while it is active", () => {
    renderAt("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Open navigation" }));
    const drawer = within(screen.getByRole("dialog", { name: "Navigation" }));

    expect(drawer.queryByRole("link", { name: "Routines" })).toBeNull();

    cleanup();
    renderAt("/live/tasks");
    fireEvent.click(screen.getByRole("button", { name: "Open navigation" }));

    expect(within(screen.getByRole("dialog", { name: "Navigation" })).getByRole("link", { name: "Routines" })).toBeInTheDocument();
  });

  it("opens from More in the bottom bar and closes on Escape", () => {
    nav.pathname = "/dashboard";
    render(
      <ScopeProvider>
        <Sidebar versions={<span>web 1</span>} user={{ name: "Ana Souza", email: "ana@example.com" }} org={org} orgs={[org]} grants={{}} />
        <BottomNav />
      </ScopeProvider>,
    );
    expect(screen.queryByRole("dialog", { name: "Navigation" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    expect(screen.getByRole("dialog", { name: "Navigation" })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Navigation" })).toBeNull();
  });
});
