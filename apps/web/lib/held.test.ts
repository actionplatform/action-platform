import { describe, expect, it } from "vitest";
import { approvalPath, heldOf, settle } from "./held";

describe("held calls", () => {
  it("reads a 202 answer as the request it opened", () => {
    expect(heldOf({ approval: "r1", message: "waiting for approval: r1" })).toEqual({ approval: "r1", message: "waiting for approval: r1" });
  });

  it("takes anything else as the call's own answer", () => {
    expect(heldOf(null)).toBeNull();
    expect(heldOf(undefined)).toBeNull();
    expect(heldOf({ items: [] })).toBeNull();
    expect(heldOf({ job: "j1", approval: "r1", message: "waiting for approval: r1" })).toBeNull();
  });

  it("settles a call into its data or the request holding it", () => {
    const done = settle<{ items: string[] }>({ items: ["prod"] });
    expect(done).toEqual({ ok: true, data: { items: ["prod"] } });
    const held = settle<null>({ approval: "r1", message: "waiting for approval: r1" });
    expect(held).toEqual({ ok: true, held: { approval: "r1", message: "waiting for approval: r1" } });
  });

  it("links the request page", () => {
    expect(approvalPath("r 1")).toBe("/approvals/r%201");
  });
});
