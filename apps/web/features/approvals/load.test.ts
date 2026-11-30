import { beforeEach, describe, expect, it, vi } from "vitest";

const v1 = vi.hoisted(() => ({ approvalCounts: vi.fn(), approvals: vi.fn() }));
vi.mock("@/lib/v1", () => ({ v1 }));

import { toDecide } from "./load";

beforeEach(() => {
  vi.clearAllMocks();
});

describe("navigation badge", () => {
  it("reads the counts endpoint, never the list", async () => {
    v1.approvalCounts.mockResolvedValue({ pending: 5, history: 12, to_decide: 3 });
    expect(await toDecide()).toBe(3);
    expect(v1.approvalCounts).toHaveBeenCalledTimes(1);
    expect(v1.approvals).not.toHaveBeenCalled();
  });

  it("shows no badge when the counts cannot be read", async () => {
    v1.approvalCounts.mockRejectedValue(new Error("offline"));
    expect(await toDecide()).toBe(0);
  });
});
