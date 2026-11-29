import { describe, expect, it } from "vitest";
import { FAST_POLL_MS, rolloutPollMs, WAITING_POLL_MS } from "./rollout-poll";

describe("rolloutPollMs", () => {
  it("polls fast while something runs", () => {
    expect(rolloutPollMs(["running"])).toBe(FAST_POLL_MS);
    expect(rolloutPollMs(["rolling_back"])).toBe(FAST_POLL_MS);
    expect(rolloutPollMs([])).toBe(FAST_POLL_MS);
  });

  it("backs off while every rollout is paused or awaiting approval", () => {
    expect(rolloutPollMs(["paused"])).toBe(WAITING_POLL_MS);
    expect(rolloutPollMs(["awaiting_approval", "paused"])).toBe(WAITING_POLL_MS);
    expect(WAITING_POLL_MS).toBeGreaterThanOrEqual(30000);
  });

  it("stays fast when one rollout still moves", () => {
    expect(rolloutPollMs(["paused", "running"])).toBe(FAST_POLL_MS);
  });
});
