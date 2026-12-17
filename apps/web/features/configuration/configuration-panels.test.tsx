import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AppView } from "@/features/projects";
import type { DeployTargetList, DeployTargetRow } from "@/lib/v1";

vi.mock("./actions", () => ({ addDeployTarget: vi.fn(), updateDeployTarget: vi.fn(), removeDeployTarget: vi.fn(), startChangeRun: vi.fn(), mergeChangeRun: vi.fn(), commitChanges: vi.fn(), discardChanges: vi.fn(), exportManifest: vi.fn(), saveManifest: vi.fn(), setCloudTarget: vi.fn() }));
vi.mock("@/features/configuration/actions", () => ({ commitChanges: vi.fn(), discardChanges: vi.fn(), exportManifest: vi.fn(), saveManifest: vi.fn(), setCloudTarget: vi.fn() }));
vi.mock("@/features/activity/actions", () => ({ planBranch: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import { ConfigurationPanels } from "./configuration-panels";

const view = { projectId: "p1", registryId: "r1", appId: "a1", can: { "app.configure": true }, workingTree: "clean", deploy: { target: "aws/lambda" }, services: [], manifest: "[deploy]\n", manifestMirrored: true, type: "web", language: "python" } as unknown as AppView;
const flow = { defaultMode: "manual" as const, scopes: [] };
const clouds = [{ name: "aws/lambda", description: "Lambda", source: "official" }];

function row(name: string, legacy: boolean): DeployTargetRow {
  return { name, kind: name, run_by: "platform", stages: [], workflow: "", job: "", version_parameter: "", stage_parameter: "", observe: null, options: {}, legacy, overlay: "applied", overlay_name: null, guarded: false };
}

function data(targets: DeployTargetRow[]): DeployTargetList {
  return { targets, kinds: [], scopes: [], guarded_scopes: [], runners: ["platform"], overlaps: {}, pending: false };
}

describe("ConfigurationPanels", () => {
  afterEach(cleanup);

  it("an app with one legacy target keeps the Deploy target form beside the list", () => {
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={data([row("aws/lambda", true)])} />);

    expect(screen.getByRole("heading", { name: "Deploy targets" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Deploy target" })).toBeInTheDocument();
    expect(screen.getByText("Cloud")).toBeInTheDocument();
  });

  it("an app with no target keeps the form to apply a first overlay", () => {
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={data([])} />);

    expect(screen.getByRole("heading", { name: "Deploy target" })).toBeInTheDocument();
  });

  it("an app with several targets lists them without the single-target form", () => {
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={data([row("aws/lambda", false), row("pypi", false)])} />);

    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.queryByRole("heading", { name: "Deploy target" })).toBeNull();
  });

  it("without release permission the overlay form is blocked when a scope is medium or above", () => {
    const guarded = { ...data([]), guarded_scopes: ["prod"] };
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={guarded} />);

    expect(screen.getByText(/prod is medium or above/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Apply overlay/ })).toBeDisabled();
  });

  it("with release permission the overlay form stays open on a production scope", () => {
    const guarded = { ...data([]), guarded_scopes: ["prod"] };
    render(<ConfigurationPanels view={{ ...view, can: { "app.configure": true, "app.release": true } } as AppView} clouds={clouds} flow={flow} targets={guarded} />);

    expect(screen.queryByText(/prod is medium or above/)).toBeNull();
  });

  it("the manifest editor says which edits need release permission", () => {
    const guarded = { ...data([{ ...row("live", false), guarded: true }, row("preview", false)]), guarded_scopes: ["prod"] };
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={guarded} />);

    expect(screen.getByText(/needs release permission\. Other edits save as usual\./)).toBeInTheDocument();
    expect(screen.getAllByText("live").length).toBeGreaterThan(0);
  });

  it("the manifest editor shows no such note with release permission or without a production scope", () => {
    render(<ConfigurationPanels view={view} clouds={clouds} flow={flow} targets={data([row("preview", false)])} />);

    expect(screen.queryByText(/Other edits save as usual/)).toBeNull();
  });
});
