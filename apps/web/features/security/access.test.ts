import { describe, expect, it } from "vitest";
import { canAcceptRisk, canScan } from "./access";

describe("security access", () => {
  it("scans with app.sync", () => {
    expect(canScan({ "app.sync": true })).toBe(true);
    expect(canScan({ "app.sync": false })).toBe(false);
    expect(canScan({})).toBe(false);
  });

  it("accepts a risk with project.manage", () => {
    expect(canAcceptRisk({ "project.manage": true })).toBe(true);
    expect(canAcceptRisk({ "app.sync": true })).toBe(false);
  });
});
