import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CalendarMonth, FreezeRow } from "@/lib/v1";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace }),
  usePathname: () => "/calendar",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./actions", () => ({ loadCalendar: vi.fn(), switchFreeze: vi.fn(), createFreeze: vi.fn(), setTimezone: vi.fn() }));

import { CalendarView } from "./calendar-view";

function freeze(n: number): FreezeRow {
  return { id: `f${n}`, name: `Freeze ${n}`, starts_at: "2026-11-27T18:00:00", ends_at: "2026-11-30T08:00:00", repeat: "weekly", criticalities: ["critical"], app_ids: [], project_id: null, enabled: true, can_edit: true, created_at: "2026-11-20T10:00:00Z", updated_at: "2026-11-20T10:00:00Z" };
}

const calendar: CalendarMonth = { month: "2026-11", timezone: "UTC", today: "2026-11-30", apps: [], days: [], freezes: Array.from({ length: 12 }, (_, i) => freeze(i + 1)) };

function view() {
  return render(<CalendarView initial={calendar} canCreateOrganization={false} manageableProjects={[]} projects={[]} />);
}

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("Calendar freezes paging", () => {
  it("lists ten freezes on the first page", () => {
    view();
    expect(screen.getByText("1–10 of 12 freezes")).toBeInTheDocument();
    expect(screen.queryByText("Freeze 11")).toBeNull();
  });

  it("reads the page from the URL", () => {
    nav.search = "freezes_page=2";
    view();
    expect(screen.getByText("11–12 of 12 freezes")).toBeInTheDocument();
    expect(screen.getByText("Freeze 11")).toBeInTheDocument();
  });

  it("clamps a page past the end", () => {
    nav.search = "freezes_page=8";
    view();
    expect(screen.getByText("11–12 of 12 freezes")).toBeInTheDocument();
  });

  it("writes the next page to the URL", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/calendar?freezes_page=2", { scroll: false });
  });
});
