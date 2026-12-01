// @vitest-environment node
import { describe, expect, it } from "vitest";
import config from "./next.config";

describe("next config", () => {
  it("does not name the framework in a response header", () => {
    expect(config.poweredByHeader).toBe(false);
  });
});
