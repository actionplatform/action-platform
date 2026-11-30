import { describe, expect, it } from "vitest";
import type { DeployTargetList, DeployTargetRow } from "@/lib/v1";
import { formOf, overlaps, refusal, requestOf, runnerLabel, scopesLabel } from "./deploy-targets";

function row(patch: Partial<DeployTargetRow>): DeployTargetRow {
  return { name: "aws/lambda", kind: "aws/lambda", run_by: "platform", stages: [], workflow: "", job: "", version_parameter: "", stage_parameter: "", observe: null, options: {}, legacy: false, overlay: "not_needed", overlay_name: null, guarded: false, ...patch };
}

function list(targets: DeployTargetRow[]): DeployTargetList {
  return {
    targets,
    kinds: [
      { kind: "aws/lambda", label: "AWS Lambda", source: "plugin", plugin: "aws-lambda", connected: true, reason: null, overlay: "aws/lambda", icon: null, description: "" },
      { kind: "pypi", label: "pypi", source: "builtin", plugin: null, connected: true, reason: null, overlay: null, icon: null, description: "" },
    ],
    scopes: ["dev", "prod"],
    guarded_scopes: ["prod"],
    runners: ["platform", "github_actions"],
    overlaps: {},
    pending: false,
  };
}

describe("labels", () => {
  it("says how a target runs and which scopes it serves", () => {
    expect(runnerLabel(row({}))).toBe("Platform");
    expect(runnerLabel(row({ run_by: "github_actions", workflow: "deploy.yml" }))).toBe("GitHub Actions · deploy.yml");
    expect(runnerLabel(row({ run_by: "jenkins", job: "team/app" }))).toBe("Jenkins · team/app");
    expect(scopesLabel([])).toBe("All scopes");
    expect(scopesLabel(["dev", "prod"])).toBe("dev, prod");
  });

  it("lists the scopes more than one target serves", () => {
    expect(overlaps({ ...list([]), overlaps: { dev: ["a"], prod: ["a", "b"] } })).toEqual([{ scope: "prod", targets: ["a", "b"] }]);
  });
});

describe("form", () => {
  it("starts on the first connected kind and applies its overlay", () => {
    expect(formOf(list([]), null)).toMatchObject({ kind: "aws/lambda", name: "aws/lambda", runBy: "platform", stages: [], overlay: true });
  });

  it("an edit starts from the row and offers a missing overlay", () => {
    const form = formOf(list([]), row({ name: "p", kind: "pypi", run_by: "github_actions", workflow: "w.yml", stages: ["prod"], overlay: "missing" }));
    expect(form).toMatchObject({ name: "p", runBy: "github_actions", workflow: "w.yml", stages: ["prod"], overlay: true });
  });

  it("builds the request: workflow only for a CI run, options kept on an edit", () => {
    const base = { name: " ", kind: "pypi", stages: ["prod"], runBy: "github_actions", workflow: " publish.yml ", job: "", versionParameter: "version", overlay: false };
    expect(requestOf(base, null)).toMatchObject({ name: "pypi", run_by: "github_actions", workflow: "publish.yml", job: null, version_parameter: "version", options: {}, overlay: false });
    expect(requestOf({ ...base, runBy: "platform" }, row({ options: { region: "us-east-1" }, observe: false }))).toMatchObject({ run_by: "platform", workflow: null, version_parameter: null, options: { region: "us-east-1" }, observe: false });
    expect(requestOf({ ...base, runBy: "jenkins", job: "team/app" }, null)).toMatchObject({ workflow: null, job: "team/app" });
  });
});

describe("refusal", () => {
  const data = list([row({ stages: ["dev", "prod"] })]);
  const form = { name: "second", kind: "aws/lambda", stages: ["prod"], runBy: "platform", workflow: "", job: "", versionParameter: "", overlay: false };

  it("refuses a platform target of the same kind on a scope another serves", () => {
    expect(refusal(form, data, null)).toMatch(/aws\/lambda is also run by the platform .* serves prod/);
    expect(refusal({ ...form, stages: [] }, data, null)).toMatch(/dev, prod/);
  });

  it("allows disjoint scopes, other kinds and an edit of the target itself", () => {
    expect(refusal(form, list([row({ stages: ["dev"] })]), null)).toBeNull();
    expect(refusal({ ...form, kind: "pypi", name: "pypi" }, data, null)).toBeNull();
    expect(refusal({ ...form, name: "aws/lambda" }, data, data.targets[0])).toBeNull();
  });

  it("refuses a repeated name, a missing kind and a CI target without a workflow", () => {
    expect(refusal({ ...form, name: "aws/lambda", stages: [] }, data, null)).toMatch(/already exists/);
    expect(refusal({ ...form, kind: "" }, data, null)).toBe("Pick a kind.");
    expect(refusal({ ...form, kind: "pypi", name: "p", runBy: "github_actions" }, data, null)).toMatch(/workflow file/);
  });

  it("treats an app without scopes as every scope", () => {
    expect(refusal({ ...form, stages: [] }, { ...data, scopes: [], targets: [row({})] }, null)).toMatch(/every scope/);
  });

  it("keeps a role without release off the scopes of criticality medium or above", () => {
    const pypi = { ...form, kind: "pypi", name: "pypi" };
    expect(refusal({ ...pypi, stages: ["prod"] }, data, null, false)).toMatch(/prod is of criticality medium or above/);
    expect(refusal({ ...pypi, stages: [] }, data, null, false)).toMatch(/prod is of criticality medium or above/);
    expect(refusal({ ...pypi, stages: ["dev"] }, data, null, false)).toBeNull();
    expect(refusal({ ...pypi, stages: ["prod"] }, data, null, true)).toBeNull();
  });
});
