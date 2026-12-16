import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FakeSource } from "./fake-source";
import { machine, snapshot } from "./fixtures";

vi.mock("./actions", () => ({ liveSnapshot: vi.fn(), liveTask: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/live/machines", useSearchParams: () => new URLSearchParams() }));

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
});
