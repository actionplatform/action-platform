import { describe, expect, it } from "vitest";
import { eventHref } from "./event-row";

describe("eventHref", () => {
  it("opens the tab where each kind of event lives", () => {
    const at = (kind: string) => eventHref({ kind, project_id: "p1", app_id: "a1" });
    expect(at("release")).toBe("/projects/p1/apps/a1/releases");
    expect(at("deployment")).toBe("/projects/p1/apps/a1/deployments");
    expect(at("ci_run")).toBe("/projects/p1/apps/a1/pipelines");
    expect(at("pull_request")).toBe("/projects/p1/apps/a1");
    expect(at("protection")).toBe("/projects/p1/apps/a1/settings");
    expect(at("move")).toBe("/projects/p1/apps/a1");
  });
});
