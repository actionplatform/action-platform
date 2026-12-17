import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ByAppTable } from "./by-app-table";
import type { AppSecurity } from "./types";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), push: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const apps = Array.from({ length: 14 }, (_, i) => ({ app_id: `a${i + 1}`, name: `app-${i + 1}`, critical: 0, high: 1, medium: 0, low: 0, production: null, sources: [], error: null, scanned_at: null })) as unknown as AppSecurity[];

afterEach(() => {
  cleanup();
  search = "";
});

describe("ByAppTable", () => {
  it("pages the apps ten at a time", () => {
    render(<ByAppTable apps={apps} />);

    expect(screen.getAllByText("app-10").length).toBeGreaterThan(0);
    expect(screen.queryByText("app-11")).toBeNull();
    expect(screen.getByText("1–10 of 14 apps")).toBeInTheDocument();
  });

  it("keeps its page apart from the findings table", () => {
    search = "page=3&apps_page=2";
    render(<ByAppTable apps={apps} />);

    expect(screen.getAllByText("app-14").length).toBeGreaterThan(0);
    expect(screen.getByText("11–14 of 14 apps")).toBeInTheDocument();
  });
});
