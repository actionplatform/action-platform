import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const v1 = vi.hoisted(() => ({ createContextEntry: vi.fn(), changeContextEntry: vi.fn(), deleteContextEntry: vi.fn() }));
const refreshProject = vi.hoisted(() => vi.fn());

vi.mock("@/lib/revalidate", () => ({ refreshProject }));
vi.mock("@/lib/session", () => ({ requireOrg: vi.fn() }));
vi.mock("@/lib/v1", () => ({ v1 }));

import { changeEntry, createEntry, deleteEntry } from "./actions";

const entry = { id: "e1", title: "Runbook", body: "x", tags: [] };
const body = { title: "Runbook", body: "x", tags: [] };

beforeEach(() => {
  vi.clearAllMocks();
});

describe("createEntry", () => {
  it("creates on an app and refreshes the project", async () => {
    v1.createContextEntry.mockResolvedValue(entry);

    expect(await createEntry("p1", "a1", body)).toEqual({ ok: true, data: entry });
    expect(v1.createContextEntry).toHaveBeenCalledWith("p1", "a1", body);
    expect(refreshProject).toHaveBeenCalledWith("p1");
  });

  it("creates on the project when there is no app", async () => {
    v1.createContextEntry.mockResolvedValue(entry);

    await createEntry("p1", null, body);

    expect(v1.createContextEntry).toHaveBeenCalledWith("p1", null, body);
  });

  it("shows the platform's refusal", async () => {
    v1.createContextEntry.mockRejectedValue(new ApiError(413, "the body is over 8 KB", "context_too_large"));

    expect(await createEntry("p1", "a1", body)).toEqual({ ok: false, error: "the body is over 8 KB" });
    expect(refreshProject).not.toHaveBeenCalled();
  });
});

describe("changeEntry", () => {
  it("patches the entry by id", async () => {
    v1.changeContextEntry.mockResolvedValue(entry);

    expect(await changeEntry("p1", "a1", "e1", { title: "New" })).toEqual({ ok: true, data: entry });
    expect(v1.changeContextEntry).toHaveBeenCalledWith("p1", "a1", "e1", { title: "New" });
  });

  it("hides a server failure behind the generic message", async () => {
    v1.changeContextEntry.mockRejectedValue(new ApiError(500, "traceback"));

    expect(await changeEntry("p1", null, "e1", {})).toEqual({ ok: false, error: "Something went wrong. Try again in a moment." });
  });
});

describe("deleteEntry", () => {
  it("deletes by id and refreshes the project", async () => {
    v1.deleteContextEntry.mockResolvedValue(undefined);

    expect(await deleteEntry("p1", "a1", "e1")).toEqual({ ok: true, data: null });
    expect(v1.deleteContextEntry).toHaveBeenCalledWith("p1", "a1", "e1");
    expect(refreshProject).toHaveBeenCalledWith("p1");
  });

  it("shows why it could not be deleted", async () => {
    v1.deleteContextEntry.mockRejectedValue(new ApiError(403, "maintainer or higher"));

    expect(await deleteEntry("p1", "a1", "e1")).toEqual({ ok: false, error: "maintainer or higher" });
  });
});
