import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const jobLogs = vi.hoisted(() => vi.fn());
vi.mock("./actions", () => ({ jobLogs }));

import { LiveLog } from "./live-log";

const page = (from: number, to: number, finished = false) => ({
  ok: true as const,
  data: { lines: Array.from({ length: to - from }, (_, i) => ({ seq: from + i, at: "2026-11-28T10:00:00Z", line: `line ${from + i}` })), next: to, status: finished ? "done" : "running", kind: "deploy", no_worker: false, waiting: null, finished },
});

async function tick(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

beforeEach(() => {
  vi.useFakeTimers();
  jobLogs.mockReset();
  Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("LiveLog", () => {
  it("polls every three seconds and asks only for lines after the last one", async () => {
    jobLogs.mockResolvedValueOnce(page(0, 2)).mockResolvedValue(page(2, 3));
    render(<LiveLog jobId="j1" live />);
    await tick(0);
    expect(jobLogs).toHaveBeenLastCalledWith("j1", 0);
    expect(screen.getByText("line 1")).toBeInTheDocument();
    await tick(2999);
    expect(jobLogs).toHaveBeenCalledTimes(1);
    await tick(1);
    expect(jobLogs).toHaveBeenCalledTimes(2);
    expect(jobLogs).toHaveBeenLastCalledWith("j1", 2);
    expect(screen.getByText("line 2")).toBeInTheDocument();
  });

  it("renders only the last window of a long log and shows earlier lines on demand", async () => {
    jobLogs.mockResolvedValue(page(0, 1000));
    render(<LiveLog jobId="j1" live={false} />);
    await tick(0);
    expect(screen.getByText("Showing last 300 of 1000 lines")).toBeInTheDocument();
    expect(screen.queryByText("line 699")).not.toBeInTheDocument();
    expect(screen.getByText("line 999")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show earlier" }));
    expect(screen.getByText("Showing last 600 of 1000 lines")).toBeInTheDocument();
    expect(screen.getByText("line 400")).toBeInTheDocument();
  });

  it("stops asking once the job is finished", async () => {
    jobLogs.mockResolvedValue(page(0, 1, true));
    render(<LiveLog jobId="j1" live={false} />);
    await tick(10000);
    expect(jobLogs).toHaveBeenCalledTimes(1);
  });

  it("does not poll while the tab is hidden", async () => {
    jobLogs.mockResolvedValue(page(0, 0));
    render(<LiveLog jobId="j1" live />);
    await tick(0);
    Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
    act(() => { document.dispatchEvent(new Event("visibilitychange")); });
    jobLogs.mockClear();
    await tick(12000);
    expect(jobLogs).not.toHaveBeenCalled();
  });
});
