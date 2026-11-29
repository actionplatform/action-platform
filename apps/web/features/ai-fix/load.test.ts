import { describe, expect, it, vi } from "vitest";

const aiSettings = vi.fn();
vi.mock("@/lib/v1", () => ({ v1: { aiSettings: () => aiSettings() } }));

import { aiFixStatus } from "./load";

const on = { available: true, enabled: true, has_key: true };

describe("aiFixStatus", () => {
  it("offers CI mode whenever AI is on with a key, sandbox or not", async () => {
    aiSettings.mockResolvedValueOnce({ ...on, mode: "ci", sandbox: { status: "unavailable", reason: "no live worker takes ai_fix jobs", isolation: "" } });
    expect(await aiFixStatus()).toEqual({ available: true });
  });

  it("gates sandbox mode on a ready sandbox and says why", async () => {
    aiSettings.mockResolvedValueOnce({ ...on, mode: "sandbox", sandbox: { status: "ready", reason: "", isolation: "container" } });
    expect(await aiFixStatus()).toEqual({ available: true });

    aiSettings.mockResolvedValueOnce({ ...on, mode: "sandbox", sandbox: { status: "unavailable", reason: "no live worker takes ai_fix jobs", isolation: "" } });
    const status = await aiFixStatus();
    expect(status.available).toBe(false);
    expect(!status.available && status.reason).toContain("no live worker takes ai_fix jobs");
  });

  it("names AI off, no key and a failed read", async () => {
    aiSettings.mockResolvedValueOnce({ available: false, enabled: false, has_key: true, mode: "ci" });
    expect(await aiFixStatus()).toEqual({ available: false, reason: "AI is turned off for this organization." });

    aiSettings.mockResolvedValueOnce({ available: false, enabled: true, has_key: false, mode: "ci" });
    expect(await aiFixStatus()).toEqual({ available: false, reason: "No API key saved." });

    aiSettings.mockRejectedValueOnce(new Error("down"));
    expect(await aiFixStatus()).toEqual({ available: false, reason: "AI settings could not be read: down" });
  });
});
