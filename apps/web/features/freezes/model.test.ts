import { describe, expect, it } from "vitest";
import { ALL_APPS, appFilter, bandLabel, barWidth, dayTitle, draftProblem, freezeReach, freezeWhen, heldText, monthLabel, shiftMonth, type FreezeDraft } from "./model";

const draft = (over: Partial<FreezeDraft> = {}): FreezeDraft => ({ name: "Weekend", startsAt: "2026-11-27T18:00", endsAt: "2026-11-30T08:00", repeat: "weekly", criticalities: ["high"], appIds: [], projectId: "", ...over });

describe("freeze model", () => {
  it("labels a band as the API draws it", () => {
    expect(bandLabel({ starts: "18:00", ends: null })).toBe("from 18:00");
    expect(bandLabel({ starts: null, ends: "08:00" })).toBe("until 08:00");
    expect(bandLabel({ starts: null, ends: null })).toBe("all day");
    expect(bandLabel({ starts: "10:00", ends: "12:30" })).toBe("10:00–12:30");
  });

  it("moves between months across a year", () => {
    expect(shiftMonth("2026-12", 1)).toBe("2027-01");
    expect(shiftMonth("2026-01", -1)).toBe("2025-12");
    expect(monthLabel("2026-11")).toBe("November 2026");
    expect(dayTitle("2026-11-29")).toBe("Sunday, 29 November");
  });

  it("says when a freeze holds, weekly by weekday and once by date", () => {
    expect(freezeWhen({ starts_at: "2026-11-27T18:00:00", ends_at: "2026-11-30T08:00:00", repeat: "weekly" })).toBe("Every Fri 18:00 → Mon 08:00");
    expect(freezeWhen({ starts_at: "2026-12-21T00:00:00", ends_at: "2027-01-04T08:00:00", repeat: "none" })).toBe("Mon 21 Dec 00:00 → Mon 4 Jan 08:00");
  });

  it("says what a freeze reaches", () => {
    const names = { apps: { a1: "api" }, projects: { p1: "Web" } };
    expect(freezeReach({ criticalities: ["critical", "high"], app_ids: [], project_id: null }, names)).toBe("high, critical scopes · every app · every project");
    expect(freezeReach({ criticalities: ["high"], app_ids: ["a1"], project_id: "p1" }, names)).toBe("high scopes · api · Web");
  });

  it("counts the deploys a freeze would have held", () => {
    const day = { date: "2026-11-28", in_month: true, freezes: [], held: 1, deploys: [{ app_id: "a1", app: "api", project_id: "p1", count: 2, last_version: "1.0.0", last_at: "2026-11-28T10:00:00Z" }] };
    expect(heldText(day)).toMatch(/^1 of 2 production deploys/);
    expect(barWidth(0, 20)).toBe("12%");
    expect(barWidth(20, 20)).toBe("100%");
  });

  it("refuses a draft the API would refuse", () => {
    expect(draftProblem(draft())).toBeNull();
    expect(draftProblem(draft({ name: " " }))).toMatch(/Name/);
    expect(draftProblem(draft({ endsAt: "2026-11-27T17:00" }))).toMatch(/end after/);
    expect(draftProblem(draft({ endsAt: "2026-12-05T18:01" }))).toMatch(/seven days/);
    expect(draftProblem(draft({ repeat: "none", endsAt: "2027-01-04T08:00" }))).toBeNull();
    expect(draftProblem(draft({ criticalities: [] }))).toMatch(/criticality/);
  });

  it("reads All apps as no filter and anything else as one app", () => {
    expect(appFilter(ALL_APPS)).toBeNull();
    expect(appFilter("a1")).toBe("a1");
  });
});
