import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ScopeProvider } from "./scope";
import { Sidebar } from "./sidebar";

const nav = vi.hoisted(() => ({ pathname: "/dashboard" }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), usePathname: () => nav.pathname }));
vi.mock("@/app/(app)/actions", () => ({ switchOrganization: vi.fn() }));
vi.mock("@/lib/auth-actions", () => ({ signOut: vi.fn() }));

const org = { id: "o1", name: "Acme", slug: "acme" };

function renderAt(pathname: string, showAdmin = false, counts: Record<string, number> = {}) {
  nav.pathname = pathname;
  render(
    <ScopeProvider>
      <Sidebar versions={<span>web 1</span>} user={{ name: "Ana Souza", email: "ana@example.com" }} org={org} orgs={[org]} showAdmin={showAdmin} counts={counts} />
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
      ["Templates", "/templates"],
      ["Approvals", "/approvals"],
      ["Policies", "/policies"],
      ["Calendar", "/calendar"],
      ["Connect", "/connect"],
      ["Team", "/organization"],
      ["Settings", "/settings"],
    ]);
  });

  it("shows how many approvals wait for the caller on Approvals", () => {
    const rail = renderAt("/dashboard", false, { "/approvals": 3 });
    const link = rail.getByRole("link", { name: "Approvals, 3 waiting" });
    expect(link).toHaveTextContent("3");
    cleanup();
    expect(renderAt("/dashboard", false, { "/approvals": 0 }).getByRole("link", { name: "Approvals" })).not.toHaveTextContent(/\d/);
  });

  it("marks only the destination of the route as current", () => {
    const rail = renderAt("/projects/p1/apps/a1");
    expect(rail.getAllByRole("link").filter((a) => a.getAttribute("aria-current") === "page").map((a) => a.getAttribute("aria-label"))).toEqual(["Projects"]);
  });

  it("hides Admin unless allowed", () => {
    expect(renderAt("/dashboard").queryByRole("link", { name: "Admin" })).toBeNull();
    cleanup();
    const rail = renderAt("/admin", true);
    expect(rail.getByRole("link", { name: "Admin" })).toHaveAttribute("aria-current", "page");
  });

  it("opens the Connect panel on a deep link and highlights the sub-page", () => {
    const rail = renderAt("/connect/observability");
    expect(rail.getByRole("link", { name: "Connect" })).toHaveAttribute("aria-current", "page");
    const panel = within(screen.getByRole("complementary", { name: "Connect pages" }));
    expect(panel.getAllByRole("link").map((a) => a.textContent)).toEqual(["Git", "CI", "Cloud", "Observability", "Notifications"]);
    expect(panel.getByRole("link", { name: "Observability" })).toHaveAttribute("aria-current", "page");
    expect(panel.getByRole("link", { name: "Git" })).not.toHaveAttribute("aria-current");
  });

  it("opens the Team panel with its own pages", () => {
    renderAt("/organization/teams");
    const panel = within(screen.getByRole("complementary", { name: "Team pages" }));
    expect(panel.getAllByRole("link").map((a) => a.textContent)).toEqual(["Members", "Teams", "Access", "Sessions"]);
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
