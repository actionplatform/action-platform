import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HubVersionRow } from "@/lib/api/hub";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, refresh: vi.fn() }),
  usePathname: () => "/hub/i1",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./actions", () => ({ yankVersion: vi.fn() }));

import { VersionsList } from "./versions-list";

function version(n: number): HubVersionRow {
  return { id: `v${n}`, version: `1.0.${n}`, targets: ["claude"], size: 1024, changelog: null, quality_score: 90, yanked_at: null, created_at: "2026-01-01T00:00:00Z" } as unknown as HubVersionRow;
}

const versions = Array.from({ length: 13 }, (_, i) => version(i + 1));

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("VersionsList paging", () => {
  it("shows ten versions and the range", () => {
    render(<VersionsList itemId="i1" versions={versions} canYank />);
    expect(screen.getAllByRole("listitem")).toHaveLength(10);
    expect(screen.getByText("1–10 of 13 versions")).toBeInTheDocument();
  });

  it("shows the remainder on the second page and clamps beyond it", () => {
    nav.search = "versions_page=2";
    const first = render(<VersionsList itemId="i1" versions={versions} canYank />);
    expect(screen.getAllByRole("listitem")).toHaveLength(3);
    first.unmount();
    nav.search = "versions_page=9";
    render(<VersionsList itemId="i1" versions={versions} canYank />);
    expect(screen.getByText("11–13 of 13 versions")).toBeInTheDocument();
  });

  it("writes the page to the URL", () => {
    render(<VersionsList itemId="i1" versions={versions} canYank />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/hub/i1?versions_page=2", { scroll: false });
  });

  it("shows no footer when there is no version", () => {
    render(<VersionsList itemId="i1" versions={[]} canYank />);
    expect(screen.getByText("No versions yet.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
  });
});
