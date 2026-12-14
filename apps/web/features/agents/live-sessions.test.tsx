import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => nav }));

import { LiveSessions, POLL_MS, RETRY_MS, SETTLE_MS, STREAM } from "./live-sessions";

class FakeSource {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;
  static made: FakeSource[] = [];

  readyState = FakeSource.CONNECTING;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  listeners = new Map<string, ((m: { data: string }) => void)[]>();
  closed = false;

  constructor(public url: string) {
    FakeSource.made.push(this);
  }

  addEventListener(kind: string, fn: (m: { data: string }) => void) {
    this.listeners.set(kind, [...(this.listeners.get(kind) ?? []), fn]);
  }

  close() {
    this.closed = true;
    this.readyState = FakeSource.CLOSED;
  }

  open() {
    this.readyState = FakeSource.OPEN;
    this.onopen?.();
  }

  send(kind: string, data: object) {
    for (const fn of this.listeners.get(kind) ?? []) fn({ data: JSON.stringify(data) });
  }

  fail(closed: boolean) {
    this.readyState = closed ? FakeSource.CLOSED : FakeSource.CONNECTING;
    this.onerror?.();
  }
}

const latest = () => FakeSource.made[FakeSource.made.length - 1];

beforeEach(() => {
  vi.useFakeTimers();
  FakeSource.made = [];
  nav.refresh.mockClear();
  vi.stubGlobal("EventSource", FakeSource);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("LiveSessions", () => {
  it("refreshes once for a burst of session events of its app", () => {
    render(<LiveSessions appId="a1" />);
    const source = latest();
    act(() => source.open());

    expect(source.url).toBe(STREAM);

    act(() => {
      source.send("session.created", { app_id: "a1" });
      source.send("session.updated", { app_id: "a1" });
      vi.advanceTimersByTime(SETTLE_MS);
    });

    expect(nav.refresh).toHaveBeenCalledTimes(1);
  });

  it("ignores events of other apps", () => {
    render(<LiveSessions appId="a1" />);
    act(() => {
      latest().open();
      latest().send("session.closed", { app_id: "a2" });
      vi.advanceTimersByTime(SETTLE_MS);
    });

    expect(nav.refresh).not.toHaveBeenCalled();
  });

  it("polls while the stream is down and reconnects, catching up once open", () => {
    render(<LiveSessions appId="a1" />);
    const first = latest();
    act(() => first.fail(true));

    expect(first.closed).toBe(true);

    act(() => vi.advanceTimersByTime(RETRY_MS));

    expect(FakeSource.made).toHaveLength(2);

    act(() => vi.advanceTimersByTime(POLL_MS - RETRY_MS));

    expect(nav.refresh).toHaveBeenCalledTimes(1);

    act(() => {
      latest().open();
      vi.advanceTimersByTime(SETTLE_MS);
    });

    expect(nav.refresh).toHaveBeenCalledTimes(2);

    act(() => vi.advanceTimersByTime(POLL_MS * 2));

    expect(nav.refresh).toHaveBeenCalledTimes(2);
  });

  it("falls back to polling without EventSource", () => {
    vi.stubGlobal("EventSource", undefined);
    render(<LiveSessions appId="a1" />);
    act(() => vi.advanceTimersByTime(POLL_MS));

    expect(nav.refresh).toHaveBeenCalledTimes(1);
  });

  it("closes the stream when it unmounts", () => {
    const { unmount } = render(<LiveSessions appId="a1" />);
    unmount();

    expect(latest().closed).toBe(true);
  });
});
