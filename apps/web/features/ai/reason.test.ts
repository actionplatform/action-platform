import { describe, expect, it } from "vitest";
import { aiStatusFailed, aiStatusOf } from "./reason";

describe("aiStatusOf", () => {
  it("is available when the platform says so", () => {
    expect(aiStatusOf({ available: true, enabled: true, has_key: true })).toEqual({ available: true });
  });
  it("says AI is off even when a key is saved", () => {
    expect(aiStatusOf({ available: false, enabled: false, has_key: true })).toEqual({ available: false, reason: "AI is turned off for this organization." });
  });
  it("says no key is saved when AI is on", () => {
    expect(aiStatusOf({ available: false, enabled: true, has_key: false })).toEqual({ available: false, reason: "No API key saved." });
  });
});

describe("aiStatusFailed", () => {
  it("carries the error of the settings call", () => {
    expect(aiStatusFailed(new Error("forbidden"))).toEqual({ available: false, reason: "AI settings could not be read: forbidden" });
  });
});
