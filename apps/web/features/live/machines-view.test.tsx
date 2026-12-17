import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FakeSource } from "./fake-source";
import { machine, many, snapshot } from "./fixtures";

vi.mock("./actions", () => ({ liveSnapshot: vi.fn(), liveTask: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/live/machines", useSearchParams: () => new URLSearchParams(window.location.search) }));

import { MachinesView } from "./machines-view";

const scope = { projects: [{ id: "p1", name: "acme/storefront" }], shared: true, project: null };

afterEach(() => {
  cleanup();
  FakeSource.all = [];
  vi.unstubAllGlobals();
});

describe("MachinesView", () => {
  it("shows each machine with its system, version and activity", () => {
    const view = snapshot({ machines: [machine({ name: "acme-laptop", running_tasks: 2, active_routines: 2 }), machine({ id: "m2", name: "build-linux-01", os: "Ubuntu 24.04", running_tasks: 1, active_routines: 1 })] });
    render(<MachinesView snapshot={view} scope={scope} canManage />);
    expect(screen.getByText("acme-laptop")).toBeInTheDocument();
    expect(screen.getByText("macOS 15")).toBeInTheDocument();
    expect(screen.getAllByText("Studio 1.150.0")).toHaveLength(2);
    expect(screen.getByText("2 tasks running, 2 routines active")).toBeInTheDocument();
    expect(screen.getByText("1 task running, 1 routine active")).toBeInTheDocument();
    expect(screen.getAllByText("Online")).toHaveLength(2);
  });

  it("shows an offline machine with when it was last seen", () => {
    const seen = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
    render(<MachinesView snapshot={snapshot({ machines: [machine({ online: false, last_seen_at: seen })] })} scope={scope} canManage />);
    expect(screen.getByText("Offline, seen 2 hours ago")).toBeInTheDocument();
    expect(screen.getByText("Routines wait until Studio opens")).toBeInTheDocument();
  });

  it("says no machine is online when there is none", () => {
    render(<MachinesView snapshot={snapshot({ machines: [] })} scope={scope} canManage />);
    expect(screen.getByText("No machine is online")).toBeInTheDocument();
    expect(screen.getByText("Open Action Studio on a machine with Live on.")).toBeInTheDocument();
  });

  it("flips the dot live when the machine goes offline", () => {
    vi.stubGlobal("EventSource", FakeSource);
    render(<MachinesView snapshot={snapshot({ machines: [machine()] })} scope={scope} canManage />);
    act(() => FakeSource.all[0].open());
    expect(screen.getByText("Online")).toBeInTheDocument();
    act(() => FakeSource.all[0].emit("machine.offline", { machine_id: "m1", last_seen_at: new Date().toISOString() }, "4"));
    expect(screen.getByText(/Offline, seen/)).toBeInTheDocument();
  });

  describe("paging", () => {
    const crowd = many(20, (n) => machine({ id: `m${n}`, name: `host-${String(n).padStart(2, "0")}` }));

    function crowded(search: string) {
      window.history.replaceState(null, "", `/live/machines${search}`);

      return render(<MachinesView snapshot={snapshot({ machines: crowd })} scope={scope} canManage />);
    }

    it("shows nine cards per page", () => {
      crowded("");
      expect(screen.getAllByRole("listitem")).toHaveLength(9);
      expect(screen.getByText("host-09")).toBeInTheDocument();
      expect(screen.queryByText("host-10")).toBeNull();
      expect(screen.getByText("1–9 of 20 machines")).toBeInTheDocument();
    });

    it("reads page and size from the URL with the card sizes", () => {
      crowded("?machines_page=3");
      expect(screen.getAllByRole("listitem")).toHaveLength(2);
      expect(screen.getByText("19–20 of 20 machines")).toBeInTheDocument();
      cleanup();
      crowded("?machines_per=18");
      expect(screen.getAllByRole("listitem")).toHaveLength(18);
      expect(screen.getByRole("combobox", { name: "Items per page" })).toBeInTheDocument();
    });

    it("clamps a page past the end to the last page", () => {
      crowded("?machines_page=9");
      expect(screen.getAllByRole("listitem")).toHaveLength(2);
      expect(screen.getByText("19–20 of 20 machines")).toBeInTheDocument();
    });

    it("hides the footer for nine or fewer machines", () => {
      render(<MachinesView snapshot={snapshot({ machines: many(9, (n) => machine({ id: `m${n}` })) })} scope={scope} canManage />);
      expect(screen.queryByText(/of 9 machines/)).toBeNull();
    });
  });
});
