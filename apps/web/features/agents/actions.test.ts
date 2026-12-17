import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const v1 = vi.hoisted(() => ({ saveAgentSettings: vi.fn() }));

vi.mock("@/lib/session", () => ({ requireOrg: vi.fn() }));
vi.mock("@/lib/v1", () => ({ v1 }));

import { saveAgentSettings } from "./actions";

beforeEach(() => vi.clearAllMocks());

describe("agent actions", () => {
  it("saves the setting through the API and returns what it stored", async () => {
    v1.saveAgentSettings.mockResolvedValue({ visibility: "owner" });
    expect(await saveAgentSettings("p1", { visibility: "owner" })).toEqual({ ok: true, data: { visibility: "owner" } });
    expect(v1.saveAgentSettings).toHaveBeenCalledWith("p1", { visibility: "owner" });
  });

  it("reports a refusal", async () => {
    v1.saveAgentSettings.mockRejectedValue(new ApiError(403, "no access"));
    expect(await saveAgentSettings("p1", { visibility: "owner" })).toEqual({ ok: false, error: "no access" });
  });
});
