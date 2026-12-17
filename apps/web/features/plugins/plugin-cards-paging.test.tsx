import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, refresh: vi.fn() }),
  usePathname: () => "/connect/cloud",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./actions", () => ({ savePluginOptions: vi.fn(), testPluginConnection: vi.fn(), connectionFixPrompt: vi.fn() }));

import { PluginCards, type PluginCardData } from "./plugin-cards";

function plugin(n: number): PluginCardData {
  return { slug: `plugin-${n}`, name: `Plugin ${n}`, version: "1.0.0", description: "A plugin", error: null, options: [], values: {} };
}

const plugins = Array.from({ length: 11 }, (_, i) => plugin(i + 1));

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("PluginCards paging", () => {
  it("shows nine cards per page", () => {
    render(<PluginCards plugins={plugins} canManage />);
    expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(9);
    expect(screen.getByText("1–9 of 11 plugins")).toBeInTheDocument();
  });

  it("shows the rest on page two and clamps beyond it", () => {
    nav.search = "plugins_page=6";
    render(<PluginCards plugins={plugins} canManage />);
    expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(2);
    expect(screen.getByText("10–11 of 11 plugins")).toBeInTheDocument();
  });

  it("writes the next page to the URL", () => {
    render(<PluginCards plugins={plugins} canManage />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/connect/cloud?plugins_page=2", { scroll: false });
  });

  it("has no footer without plugins", () => {
    render(<PluginCards plugins={[]} canManage />);
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
  });
});
