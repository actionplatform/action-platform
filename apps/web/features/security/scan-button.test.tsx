import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ refresh: vi.fn() }));
const actions = vi.hoisted(() => ({ scanProject: vi.fn(), scanState: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("./actions", () => actions);

import { ScanButton } from "./scan-button";

const state = (scanning: boolean) => ({ ok: true as const, data: { scanning, scanned_at: null } });

async function tick(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

beforeEach(() => {
  vi.useFakeTimers();
  actions.scanState.mockReset();
  router.refresh.mockClear();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("ScanButton polling", () => {
  it("does not poll when no scan is running", async () => {
    render(<ScanButton projectId="p" scanning={false} />);
    await tick(30000);
    expect(actions.scanState).not.toHaveBeenCalled();
  });

  it("reads the scan state and refreshes the route once the scan ends", async () => {
    actions.scanState.mockResolvedValue(state(true));
    render(<ScanButton projectId="p" scanning />);
    await tick(10000);
    expect(actions.scanState).toHaveBeenCalledWith("p");
    expect(router.refresh).not.toHaveBeenCalled();
    actions.scanState.mockResolvedValue(state(false));
    await tick(5000);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });
});
