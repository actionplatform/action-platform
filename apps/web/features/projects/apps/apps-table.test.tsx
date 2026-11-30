import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1",
  useSearchParams: () => new URLSearchParams(nav.search),
}));

import { AppsTable } from "./apps-table";

const paging = { total: 0, page: 1, per: 10 };

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("AppsTable", () => {
  it("shows the no-apps state without a query", () => {
    render(<AppsTable projectId="p1" apps={[]} paging={paging} rows={{}} manage={false} />);
    expect(screen.getAllByText("No apps yet").length).toBeGreaterThan(0);
    expect(screen.queryByText(/No apps match/)).toBeNull();
  });

  it("shows a distinct no-match state that clears the query", () => {
    nav.search = "q=zzz&apps_page=2";
    render(<AppsTable projectId="p1" apps={[]} paging={paging} rows={{}} manage={false} query="zzz" />);
    expect(screen.getAllByText('No apps match "zzz"').length).toBeGreaterThan(0);
    expect(screen.queryByText("No apps yet")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: "Clear search" }).at(-1)!);
    expect(nav.replace).toHaveBeenCalledWith("/projects/p1", { scroll: false });
  });

  it("reports the filtered count in the header and footer", () => {
    nav.search = "q=web";
    const apps = [{ id: "a1", name: "web", registryId: "r1", tearing: false }];
    render(<AppsTable projectId="p1" apps={apps} paging={{ total: 1, page: 1, per: 10 }} rows={{}} manage={false} query="web" />);
    expect(screen.getByText("1 app")).toBeInTheDocument();
    expect(screen.getByText("1–1 of 1 app")).toBeInTheDocument();
  });
});
