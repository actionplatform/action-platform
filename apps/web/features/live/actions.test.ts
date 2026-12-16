import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const v1 = vi.hoisted(() => ({ liveTask: vi.fn(), saveLiveSettings: vi.fn(), liveRoutineRuns: vi.fn() }));

vi.mock("@/lib/session", () => ({ requireOrg: vi.fn() }));
vi.mock("@/lib/v1", () => ({ v1 }));
vi.mock("./load", () => ({ loadSnapshot: vi.fn() }));

import { liveRoutineRuns, liveTask, saveLiveSettings } from "./actions";

beforeEach(() => vi.clearAllMocks());

describe("live actions", () => {
  it("answers no task, not an error, for one the caller may not see", async () => {
    v1.liveTask.mockRejectedValue(new ApiError(404, "not found"));
    expect(await liveTask("k")).toEqual({ ok: true, data: null });
  });

  it("reports a failure other than 404", async () => {
    v1.liveTask.mockRejectedValue(new ApiError(403, "no access"));
    expect(await liveTask("k")).toEqual({ ok: false, error: "no access" });
  });

  it("saves the settings through the API and returns what it stored", async () => {
    v1.saveLiveSettings.mockResolvedValue({ enabled: true, audience: "org", detail: "status" });
    expect(await saveLiveSettings("p1", { enabled: true, audience: "org", detail: "status" })).toEqual({ ok: true, data: { enabled: true, audience: "org", detail: "status" } });
    expect(v1.saveLiveSettings).toHaveBeenCalledWith("p1", { enabled: true, audience: "org", detail: "status" });
  });

  it("returns the message of a refused save", async () => {
    v1.saveLiveSettings.mockRejectedValue(new ApiError(403, "needs project.manage"));
    expect(await saveLiveSettings("p1", { enabled: false, audience: "me", detail: "status" })).toEqual({ ok: false, error: "needs project.manage" });
  });

  it("lists the items of the runs", async () => {
    v1.liveRoutineRuns.mockResolvedValue({ items: [{ run_id: "x" }] });
    expect(await liveRoutineRuns("r1")).toEqual({ ok: true, data: [{ run_id: "x" }] });
  });
});
