import { describe, expect, it } from "vitest";
import { isAdmin, managesTeam, teamsToCreateIn } from "./permissions";

const seats = [{ id: "t1", name: "Platform", role: "maintainer" }, { id: "t2", name: "Web", role: "developer" }];
const teams = [{ id: "t1" }, { id: "t2" }, { id: "t3" }];

describe("team permissions", () => {
  it("treats owners and admins as admins", () => {
    expect(isAdmin("owner")).toBe(true);
    expect(isAdmin("admin")).toBe(true);
    expect(isAdmin("member")).toBe(false);
    expect(isAdmin(null)).toBe(false);
  });

  it("lets admins and the team's maintainers manage it", () => {
    expect(managesTeam("admin", "t3", [])).toBe(true);
    expect(managesTeam("member", "t1", seats)).toBe(true);
    expect(managesTeam("member", "t2", seats)).toBe(false);
    expect(managesTeam("member", "t3", seats)).toBe(false);
  });

  it("offers a creator only the teams they maintain, and admins every team", () => {
    expect(teamsToCreateIn("member", teams, seats)).toEqual([{ id: "t1" }]);
    expect(teamsToCreateIn("owner", teams, [])).toEqual(teams);
    expect(teamsToCreateIn("member", teams, [])).toEqual([]);
  });
});
