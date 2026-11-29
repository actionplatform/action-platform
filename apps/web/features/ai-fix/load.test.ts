import { describe, expect, it, vi } from "vitest";

const aiSettings = vi.fn();
vi.mock("@/lib/v1", () => ({ v1: { aiSettings: () => aiSettings() } }));

import { aiAvailable } from "./load";

describe("aiAvailable", () => {
  it("needs AI on and a ready sandbox", async () => {
    aiSettings.mockResolvedValueOnce({ available: true, sandbox: { status: "ready", reason: "", isolation: "container" } });
    expect(await aiAvailable()).toBe(true);

    aiSettings.mockResolvedValueOnce({ available: true, sandbox: { status: "unavailable", reason: "no live worker takes ai_fix jobs", isolation: "" } });
    expect(await aiAvailable()).toBe(false);

    aiSettings.mockResolvedValueOnce({ available: false, sandbox: { status: "ready", reason: "", isolation: "" } });
    expect(await aiAvailable()).toBe(false);

    aiSettings.mockRejectedValueOnce(new Error("down"));
    expect(await aiAvailable()).toBe(false);
  });
});
