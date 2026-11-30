import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Result } from "./result";
import { useNow, usePoll, useStatusPoll } from "./use-poll";

const router = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

function hide(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
}

beforeEach(() => {
  vi.useFakeTimers();
  router.refresh.mockClear();
  hide(false);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("usePoll", () => {
  it("ticks on the interval and stops when disabled", () => {
    const tick = vi.fn();
    const { rerender } = renderHook(({ on }) => usePoll(tick, 1000, on), { initialProps: { on: true } });
    act(() => { vi.advanceTimersByTime(3000); });
    expect(tick).toHaveBeenCalledTimes(3);
    rerender({ on: false });
    act(() => { vi.advanceTimersByTime(5000); });
    expect(tick).toHaveBeenCalledTimes(3);
  });

  it("pauses while the tab is hidden and ticks at once when it is visible again", () => {
    const tick = vi.fn();
    renderHook(() => usePoll(tick, 1000, true));
    act(() => { vi.advanceTimersByTime(1000); });
    expect(tick).toHaveBeenCalledTimes(1);
    act(() => hide(true));
    act(() => { vi.advanceTimersByTime(10000); });
    expect(tick).toHaveBeenCalledTimes(1);
    act(() => hide(false));
    expect(tick).toHaveBeenCalledTimes(2);
    act(() => { vi.advanceTimersByTime(1000); });
    expect(tick).toHaveBeenCalledTimes(3);
  });

  it("does not start while the tab is hidden", () => {
    hide(true);
    const tick = vi.fn();
    renderHook(() => usePoll(tick, 1000, true));
    act(() => { vi.advanceTimersByTime(5000); });
    expect(tick).not.toHaveBeenCalled();
  });
});

describe("useNow", () => {
  it("advances the clock while enabled", () => {
    vi.setSystemTime(1000);
    const { result } = renderHook(() => useNow(true, 1000));
    act(() => { vi.advanceTimersByTime(2000); });
    expect(result.current).toBe(3000);
  });
});

describe("useStatusPoll", () => {
  const ok = (status: string): Result<{ status: string }> => ({ ok: true, data: { status } });
  const signature = (d: { status: string }) => d.status;

  it("refreshes the route only when the status changes", async () => {
    const read = vi.fn().mockResolvedValue(ok("running"));
    renderHook(() => useStatusPoll({ enabled: true, ms: 1000, read, signature, current: "running" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(read).toHaveBeenCalledTimes(3);
    expect(router.refresh).not.toHaveBeenCalled();
    read.mockResolvedValue(ok("succeeded"));
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("refreshes once per transition even before the new props arrive", async () => {
    const read = vi.fn().mockResolvedValue(ok("succeeded"));
    renderHook(() => useStatusPoll({ enabled: true, ms: 1000, read, signature, current: "running" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(4000); });
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("keeps quiet when a read fails", async () => {
    const read = vi.fn().mockResolvedValue({ ok: false, error: "down" });
    renderHook(() => useStatusPoll({ enabled: true, ms: 1000, read, signature, current: "running" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("does not read while hidden and reads again when visible", async () => {
    const read = vi.fn().mockResolvedValue(ok("running"));
    renderHook(() => useStatusPoll({ enabled: true, ms: 1000, read, signature, current: "running" }));
    act(() => hide(true));
    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(read).not.toHaveBeenCalled();
    await act(async () => { hide(false); });
    expect(read).toHaveBeenCalledTimes(1);
  });

  it("does not start a read while the previous one is still running", async () => {
    let release: (r: Result<{ status: string }>) => void = () => {};
    const read = vi.fn().mockImplementation(() => new Promise((resolve) => { release = resolve; }));
    renderHook(() => useStatusPoll({ enabled: true, ms: 1000, read, signature, current: "running" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(read).toHaveBeenCalledTimes(1);
    await act(async () => { release(ok("running")); });
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(read).toHaveBeenCalledTimes(2);
  });
});
