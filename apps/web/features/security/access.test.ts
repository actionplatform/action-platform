import { describe, expect, it } from "vitest";
import { canAcceptRisk, canScan } from "./access";

describe("security access", () => {
  it("lets developers and up scan", () => {
    expect(["owner", "admin", "deployer", "developer"].every(canScan)).toBe(true);
    expect(canScan("viewer")).toBe(false);
    expect(canScan(null)).toBe(false);
  });

  it("lets admins and owners accept a risk", () => {
    expect(canAcceptRisk("owner")).toBe(true);
    expect(canAcceptRisk("admin")).toBe(true);
    expect(canAcceptRisk("developer")).toBe(false);
    expect(canAcceptRisk("nonsense")).toBe(false);
  });
});
