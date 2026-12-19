import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { activeTab, ServiceTabs, type ServiceTab } from "./service-tabs";

const path = vi.hoisted(() => ({ value: "/s" }));
vi.mock("next/navigation", () => ({ usePathname: () => path.value }));

const TABS: ServiceTab[] = [
  { id: "secrets", label: "Secrets", href: "/s", count: 18 },
  { id: "tokens", label: "Runtime tokens", href: "/s/runtime-tokens" },
  { id: "log", label: "Access log", href: "/s/access-log" },
];

afterEach(() => {
  cleanup();
  path.value = "/s";
});

describe("activeTab", () => {
  it("picks the exact match, then the deepest parent, then the first", () => {
    expect(activeTab(TABS, "/s/access-log")).toBe("log");
    expect(activeTab(TABS, "/s/runtime-tokens/x")).toBe("tokens");
    expect(activeTab(TABS, "/s/new")).toBe("secrets");
    expect(activeTab(TABS, "/elsewhere")).toBe("secrets");
  });
});

describe("ServiceTabs", () => {
  it("links every tab to its own address and shows the count", () => {
    render(<ServiceTabs label="Secrets" tabs={TABS}>body</ServiceTabs>);

    expect(screen.getByRole("tab", { name: /Secrets/ })).toHaveTextContent("Secrets(18)");
    expect(screen.getByRole("tab", { name: "Runtime tokens" })).toHaveAttribute("href", "/s/runtime-tokens");
    expect(screen.getByRole("tab", { name: "Access log" })).toHaveAttribute("href", "/s/access-log");
  });

  it("marks the tab of the current address and only that one is in the tab order", () => {
    path.value = "/s/runtime-tokens";
    render(<ServiceTabs label="Secrets" tabs={TABS}>body</ServiceTabs>);

    expect(screen.getByRole("tab", { name: "Runtime tokens" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Runtime tokens" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: /Secrets/ })).toHaveAttribute("tabindex", "-1");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("body");
  });

  it("moves focus with the arrow keys, wrapping around", () => {
    render(<ServiceTabs label="Secrets" tabs={TABS}>body</ServiceTabs>);

    const first = screen.getByRole("tab", { name: /Secrets/ });
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Runtime tokens" })).toHaveFocus();

    fireEvent.keyDown(document.activeElement as Element, { key: "End" });
    expect(screen.getByRole("tab", { name: "Access log" })).toHaveFocus();

    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowRight" });
    expect(first).toHaveFocus();

    fireEvent.keyDown(first, { key: "ArrowLeft" });
    expect(screen.getByRole("tab", { name: "Access log" })).toHaveFocus();
  });
});
