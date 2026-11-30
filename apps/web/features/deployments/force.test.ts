import { describe, expect, it } from "vitest";
import { forceBlocker } from "./force";

const base = { tag: "v1.2.3", stage: "prod", blocked: true, frozen: false, canForce: true, force: false, reason: "" };

describe("forceBlocker", () => {
  it("lets a release that is not blocked through", () => {
    expect(forceBlocker({ ...base, blocked: false })).toBeNull();
  });

  it("offers deploying anyway only to a role that may force", () => {
    expect(forceBlocker(base)).toMatch(/or deploy anyway/);
    expect(forceBlocker({ ...base, canForce: false })).toMatch(/Only a maintainer, an admin or an owner/);
    expect(forceBlocker({ ...base, canForce: false, force: true, reason: "x" })).toMatch(/only a maintainer/);
  });

  it("asks for the reason before a forced deploy", () => {
    expect(forceBlocker({ ...base, force: true, reason: "  " })).toBe("Say why you deploy past the failed checks.");
    expect(forceBlocker({ ...base, force: true, reason: "known false positive" })).toBeNull();
  });

  it("never offers deploying anyway past a freeze", () => {
    for (const canForce of [true, false]) {
      const reply = forceBlocker({ ...base, frozen: true, canForce, force: true, reason: "incident 42" });
      expect(reply).toMatch(/a freeze holds it/);
      expect(reply).toMatch(/Only a hotfix release can ask for an approval/);
      expect(reply).not.toMatch(/deploy anyway/);
    }
  });
});
