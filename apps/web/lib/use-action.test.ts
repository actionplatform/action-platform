import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useAction } from "./use-action";

const pending = async () => ({ ok: true as const, data: { status: "running", outcome: null, error: null } });

describe("useAction", () => {
  it("reports the job id once a run answers with a job", async () => {
    const onStarted = vi.fn();
    const { result } = renderHook(() =>
      useAction<never, string>({ run: async () => ({ ok: true as const, data: { job: "job-1" } }), poll: pending, onStarted }),
    );

    act(() => result.current.execute());

    await waitFor(() => expect(onStarted).toHaveBeenCalledWith("job-1"));
    expect(result.current.step).toBe("polling");
  });

  it("does not report a job when the run answers directly", async () => {
    const onStarted = vi.fn();
    const { result } = renderHook(() =>
      useAction<never, string>({ run: async () => ({ ok: true as const, data: "done" }), poll: pending, onStarted }),
    );

    act(() => result.current.execute());

    await waitFor(() => expect(result.current.step).toBe("done"));
    expect(onStarted).not.toHaveBeenCalled();
  });
});
