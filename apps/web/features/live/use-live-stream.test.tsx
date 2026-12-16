import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { snapshot, task } from "./fixtures";
import { backoff, HIDDEN_MS, POLL_MS, streamUrl, useLiveStream, type SourceLike } from "./use-live-stream";

class FakeSource implements SourceLike {
  static all: FakeSource[] = [];
  closed = false;
  onopen: SourceLike["onopen"] = null;
  onerror: SourceLike["onerror"] = null;
  listeners: Record<string, ((event: MessageEvent<string>) => void)[]> = {};

  constructor(public url: string) {
    FakeSource.all.push(this);
  }

  addEventListener(type: string, listener: (event: MessageEvent<string>) => void) {
    (this.listeners[type] ??= []).push(listener);
  }

  close() {
    this.closed = true;
  }

  open() {
    this.onopen?.(new Event("open"));
  }

  fail() {
    this.onerror?.(new Event("error"));
  }

  emit(name: string, data: unknown, id = "") {
    for (const l of this.listeners[name] ?? []) l({ data: JSON.stringify(data), lastEventId: id } as MessageEvent<string>);
  }
}

const api = { snapshot: vi.fn(), task: vi.fn() };
const factory = (url: string) => new FakeSource(url);
const last = () => FakeSource.all[FakeSource.all.length - 1];

function mount(projectId: string | null = null) {
  return renderHook(() => useLiveStream({ initial: snapshot(), projectId, api, eventSource: factory, random: () => 0 }));
}

async function tick(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

function hidden(value: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => value });
  act(() => { document.dispatchEvent(new Event("visibilitychange")); });
}

beforeEach(() => {
  vi.useFakeTimers();
  FakeSource.all = [];
  api.snapshot.mockReset().mockResolvedValue(snapshot({ tasks: [task("a"), task("fresh")] }));
  api.task.mockReset().mockResolvedValue(null);
  Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("backoff", () => {
  it("doubles from one second up to thirty", () => {
    expect([1, 2, 3, 4, 5, 6, 7, 20].map((n) => backoff(n, () => 0))).toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000]);
  });

  it("takes at most a fifth off for jitter", () => {
    expect(backoff(3, () => 1)).toBe(3200);
    expect(backoff(10, () => 0.5)).toBe(27000);
  });
});

describe("useLiveStream", () => {
  it("opens the stream for the project and says live once it opens", () => {
    const { result } = mount("p1");
    expect(last().url).toBe("/api/v1/live/stream?project_id=p1");
    expect(result.current.status).toBe("connecting");
    act(() => last().open());
    expect(result.current.status).toBe("live");
    expect(streamUrl(null)).toBe("/api/v1/live/stream");
  });

  it("patches the state from events without a refetch", () => {
    const { result } = mount();
    act(() => last().open());
    act(() => last().emit("task.stage", { task_key: "a", stage: "implement", status: "started", at: "2026-12-16T10:02:00Z" }, "5"));
    expect(result.current.state.tasks[0].stage).toBe("implement");
    expect(result.current.state.cursor).toBe(5);
    expect(api.snapshot).not.toHaveBeenCalled();
  });

  it("fetches a task it learns of and drops one it cannot see", async () => {
    api.task.mockResolvedValueOnce(task("b")).mockResolvedValueOnce(null);
    const { result } = mount();
    act(() => last().open());
    act(() => last().emit("task.created", { task_key: "b" }, "1"));
    await tick(0);
    expect(result.current.state.tasks.map((t) => t.key)).toEqual(["b", "a"]);
    act(() => last().emit("task.created", { task_key: "hidden" }, "2"));
    await tick(0);
    expect(api.task).toHaveBeenCalledWith("hidden");
    expect(result.current.state.pending).toEqual([]);
  });

  it("loads the stages of the selected task once", async () => {
    api.task.mockResolvedValue(task("a", { stages: [{ stage: "decide", status: "started", at: "2026-12-16T10:00:00Z" }] }));
    const { result } = renderHook(() => useLiveStream({ initial: snapshot(), projectId: null, api, eventSource: factory, selected: "a" }));
    await tick(0);
    expect(api.task).toHaveBeenCalledTimes(1);
    expect(result.current.state.tasks[0].stages).toHaveLength(1);
  });

  it("asks for the selected task only once when it cannot be loaded", async () => {
    api.task.mockResolvedValue(null);
    renderHook(() => useLiveStream({ initial: snapshot(), projectId: null, api, eventSource: factory, selected: "a" }));
    await tick(0);
    await tick(0);
    expect(api.task).toHaveBeenCalledTimes(1);
  });

  it("reconnects after 1s, then 2s, and reloads the snapshot once it is back", async () => {
    const { result } = mount();
    act(() => last().open());
    act(() => last().fail());
    expect(result.current.status).toBe("reconnecting");
    expect(last().closed).toBe(true);
    expect(FakeSource.all).toHaveLength(1);

    await tick(999);
    expect(FakeSource.all).toHaveLength(1);
    await tick(1);
    expect(FakeSource.all).toHaveLength(2);

    act(() => last().fail());
    await tick(1999);
    expect(FakeSource.all).toHaveLength(2);
    await tick(1);
    expect(FakeSource.all).toHaveLength(3);

    act(() => last().open());
    await tick(0);
    expect(result.current.status).toBe("live");
    expect(api.snapshot).toHaveBeenCalledTimes(1);
    expect(result.current.state.tasks.map((t) => t.key)).toEqual(["a", "fresh"]);
  });

  it("polls the snapshot every 5s after three failures in a row and stops when the stream is back", async () => {
    const { result } = mount();

    for (let i = 0; i < 3; i += 1) {
      act(() => last().fail());
      await tick(i === 0 ? 1000 : i === 1 ? 2000 : 0);
    }

    expect(result.current.status).toBe("polling");
    expect(api.snapshot).not.toHaveBeenCalled();
    await tick(POLL_MS);
    expect(api.snapshot).toHaveBeenCalledTimes(1);
    await tick(POLL_MS);
    expect(api.snapshot).toHaveBeenCalledTimes(2);

    await tick(4000);
    act(() => last().open());
    await tick(0);
    expect(result.current.status).toBe("live");
    const calls = api.snapshot.mock.calls.length;
    await tick(POLL_MS * 3);
    expect(api.snapshot).toHaveBeenCalledTimes(calls);
  });

  it("reloads and reconnects without a cursor on reset", async () => {
    const { result } = mount();
    act(() => last().open());
    act(() => last().emit("task.log", { task_key: "a", to: 3 }, "90"));
    const first = last();
    act(() => first.emit("reset", {}));
    await tick(0);
    expect(first.closed).toBe(true);
    expect(FakeSource.all).toHaveLength(2);
    expect(api.snapshot).toHaveBeenCalledTimes(1);
    expect(result.current.state.cursor).toBe(0);
    act(() => last().emit("task.log", { task_key: "a", to: 4 }, "3"));
    expect(result.current.state.logHead.a).toBe(4);
  });

  it("closes the stream after a minute hidden and reloads when the tab comes back", async () => {
    const { result } = mount();
    act(() => last().open());
    hidden(true);
    await tick(HIDDEN_MS - 1);
    expect(last().closed).toBe(false);
    await tick(1);
    expect(last().closed).toBe(true);
    expect(result.current.status).toBe("paused");

    hidden(false);
    await tick(0);
    expect(FakeSource.all).toHaveLength(2);
    expect(api.snapshot).toHaveBeenCalledTimes(1);
  });

  it("keeps the stream when the tab comes back within a minute", async () => {
    mount();
    act(() => last().open());
    hidden(true);
    await tick(HIDDEN_MS - 1000);
    hidden(false);
    await tick(HIDDEN_MS);
    expect(FakeSource.all).toHaveLength(1);
    expect(last().closed).toBe(false);
    expect(api.snapshot).not.toHaveBeenCalled();
  });

  it("closes the stream when it unmounts", () => {
    const { unmount } = mount();
    unmount();
    expect(last().closed).toBe(true);
  });
});
