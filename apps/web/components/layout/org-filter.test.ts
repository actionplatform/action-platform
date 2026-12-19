import { describe, expect, it } from "vitest";
import { INPUT, filterOrgs, initials, moveIndex, sortOrgs } from "./org-filter";

const orgs = [
  { id: "1", name: "zeta labs", slug: "zeta" },
  { id: "2", name: "Acme", slug: "acme-inc" },
  { id: "3", name: "beta", slug: "Globex-team" },
];

describe("sortOrgs", () => {
  it("orders alphabetically ignoring case without mutating the input", () => {
    expect(sortOrgs(orgs).map((o) => o.id)).toEqual(["2", "3", "1"]);
    expect(orgs[0].id).toBe("1");
  });
});

describe("filterOrgs", () => {
  it("returns everything sorted for an empty or blank query", () => {
    expect(filterOrgs(orgs, "").map((o) => o.id)).toEqual(["2", "3", "1"]);
    expect(filterOrgs(orgs, "   ").map((o) => o.id)).toEqual(["2", "3", "1"]);
  });

  it("matches the name case-insensitively", () => {
    expect(filterOrgs(orgs, "ACM").map((o) => o.id)).toEqual(["2"]);
  });

  it("matches the slug case-insensitively", () => {
    expect(filterOrgs(orgs, "globex").map((o) => o.id)).toEqual(["3"]);
  });

  it("returns nothing when no name or slug matches", () => {
    expect(filterOrgs(orgs, "nope")).toEqual([]);
  });
});

describe("moveIndex", () => {
  it("moves down through the list and stops at the last item", () => {
    expect(moveIndex(INPUT, "ArrowDown", 3)).toBe(0);
    expect(moveIndex(1, "ArrowDown", 3)).toBe(2);
    expect(moveIndex(2, "ArrowDown", 3)).toBe(2);
  });

  it("moves up and returns to the input from the first item", () => {
    expect(moveIndex(2, "ArrowUp", 3)).toBe(1);
    expect(moveIndex(0, "ArrowUp", 3)).toBe(INPUT);
    expect(moveIndex(INPUT, "ArrowUp", 3)).toBe(INPUT);
  });

  it("stays on the input when the list is empty", () => {
    expect(moveIndex(INPUT, "ArrowDown", 0)).toBe(INPUT);
  });
});

describe("initials", () => {
  it("uses two letters for a single word and the first letters of two words", () => {
    expect(initials("acme")).toBe("AC");
    expect(initials("zeta labs inc")).toBe("ZL");
    expect(initials("  ")).toBe("?");
  });
});
