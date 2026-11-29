import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ refresh: vi.fn() }));
const actions = vi.hoisted(() => ({ tearingDown: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("../actions", () => actions);

import { LiveList } from "./live-list";

async function tick(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

beforeEach(() => {
  vi.useFakeTimers();
  actions.tearingDown.mockReset();
  router.refresh.mockClear();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("LiveList", () => {
  it("does not poll when nothing is tearing down", async () => {
    render(<LiveList tearing={[]} />);
    await tick(20000);
    expect(actions.tearingDown).not.toHaveBeenCalled();
  });

  it("refreshes the route when a teardown finishes", async () => {
    actions.tearingDown.mockResolvedValue({ ok: true, data: ["a1", "a2"] });
    render(<LiveList tearing={["a2", "a1"]} projectId="p" />);
    await tick(8000);
    expect(actions.tearingDown).toHaveBeenCalledWith("p");
    expect(router.refresh).not.toHaveBeenCalled();
    actions.tearingDown.mockResolvedValue({ ok: true, data: ["a1"] });
    await tick(4000);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });
});
