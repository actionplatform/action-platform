import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { paginate } from "@/lib/page";
import { EventsTable } from "./events-table";
import type { EventGroup } from "./events";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), push: vi.fn() }), usePathname: () => "/dashboard/activity", useSearchParams: () => new URLSearchParams() }));

afterEach(cleanup);

const event = (i: number) => ({ kind: "release", title: `v${i}`, project: "p", app: "a", project_id: "p1", app_id: "a1", detail: "", status: "verified", at: null }) as unknown as EventGroup["event"];
const groups: EventGroup[] = Array.from({ length: 12 }, (_, i) => ({ event: event(i), count: 1 }));

describe("EventsTable", () => {
  it("pages the feed with the standard footer", () => {
    render(<EventsTable page={paginate(groups, { page: 2, per: 10 })} />);
    expect(screen.getByText("11–12 of 12 events")).toBeTruthy();
    expect(screen.getByLabelText("Items per page")).toBeTruthy();
  });

  it("shows the empty state when nothing happened", () => {
    render(<EventsTable page={paginate([], { page: 1, per: 10 })} />);
    expect(screen.getAllByText("Nothing yet").length).toBeGreaterThan(0);
  });
});
