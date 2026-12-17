import { beforeEach, describe, expect, it, vi } from "vitest";
import { task } from "./fixtures";

const v1 = vi.hoisted(() => ({ liveTasks: vi.fn(), liveRoutines: vi.fn(), liveMachines: vi.fn() }));

vi.mock("@/lib/v1", () => ({ v1 }));

import { loadSnapshot, MAX_TASK_PAGES } from "./load";

beforeEach(() => {
  vi.clearAllMocks();
  v1.liveRoutines.mockResolvedValue({ items: [] });
  v1.liveMachines.mockResolvedValue({ items: [] });
});

describe("loadSnapshot", () => {
  it("follows the task cursor until the API has no more", async () => {
    v1.liveTasks
      .mockResolvedValueOnce({ items: [task("a")], next_cursor: "c1" })
      .mockResolvedValueOnce({ items: [task("b")], next_cursor: "c2" })
      .mockResolvedValueOnce({ items: [task("c")], next_cursor: null });
    const snapshot = await loadSnapshot("p1");
    expect(snapshot.tasks.map((t) => t.key)).toEqual(["a", "b", "c"]);
    expect(v1.liveTasks).toHaveBeenNthCalledWith(1, { project_id: "p1", limit: 100, cursor: undefined });
    expect(v1.liveTasks).toHaveBeenNthCalledWith(2, { project_id: "p1", limit: 100, cursor: "c1" });
    expect(v1.liveTasks).toHaveBeenNthCalledWith(3, { project_id: "p1", limit: 100, cursor: "c2" });
  });

  it("stops at the page cap when the API keeps answering a cursor", async () => {
    v1.liveTasks.mockResolvedValue({ items: [task("a")], next_cursor: "more" });
    await loadSnapshot(null);
    expect(v1.liveTasks).toHaveBeenCalledTimes(MAX_TASK_PAGES);
  });
});
