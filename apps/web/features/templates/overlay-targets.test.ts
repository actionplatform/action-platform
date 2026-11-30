import { describe, expect, it } from "vitest";
import { canApplyOverlay } from "./overlay-targets";

describe("canApplyOverlay", () => {
  it("needs app.configure", () => {
    expect(canApplyOverlay({ "app.configure": false, "app.release": true }, [])).toBe(false);
  });

  it("lets app.configure apply to an app with no scope of criticality medium or above", () => {
    expect(canApplyOverlay({ "app.configure": true, "app.release": false }, [])).toBe(true);
  });

  it("needs app.release when the app serves a guarded scope", () => {
    expect(canApplyOverlay({ "app.configure": true, "app.release": false }, ["prod"])).toBe(false);
    expect(canApplyOverlay({ "app.configure": true, "app.release": true }, ["prod"])).toBe(true);
  });
});
