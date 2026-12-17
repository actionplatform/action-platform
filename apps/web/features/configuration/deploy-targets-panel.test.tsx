import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DeployTargetList, DeployTargetRow } from "@/lib/v1";

const actions = vi.hoisted(() => ({ addDeployTarget: vi.fn(), updateDeployTarget: vi.fn(), removeDeployTarget: vi.fn(), startChangeRun: vi.fn(), migrateName: vi.fn() }));
const refresh = vi.hoisted(() => vi.fn());
const push = vi.hoisted(() => vi.fn());
vi.mock("./actions", () => actions);
const search = vi.hoisted(() => ({ value: "" }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search.value) }));

import { DeployTargetsPanel } from "./deploy-targets-panel";

function row(patch: Partial<DeployTargetRow> = {}): DeployTargetRow {
  return { name: "aws/lambda", kind: "aws/lambda", run_by: "platform", stages: [], workflow: "", job: "", version_parameter: "", stage_parameter: "", observe: null, options: { region: "us-east-1" }, legacy: true, overlay: "applied", overlay_name: "aws/lambda", guarded: false, ...patch };
}

function data(targets: DeployTargetRow[], overlaps: Record<string, string[]> = {}): DeployTargetList {
  return {
    targets,
    kinds: [
      { kind: "aws/lambda", label: "AWS Lambda", source: "plugin", plugin: "aws-lambda", connected: true, reason: null, overlay: "aws/lambda", icon: null, description: "Deploy to Lambda" },
      { kind: "vault", label: "Vault", source: "plugin", plugin: "vault", connected: false, reason: "Connect Vault under Settings › Plugins to use it.", overlay: null, icon: null, description: "" },
      { kind: "aws/amplify", label: "aws/amplify", source: "overlay", plugin: null, connected: false, reason: "No plugin deploys aws/amplify on this platform.", overlay: "aws/amplify", icon: null, description: "" },
      { kind: "pypi", label: "pypi", source: "builtin", plugin: null, connected: true, reason: null, overlay: null, icon: null, description: "" },
    ],
    scopes: ["dev", "prod"],
    guarded_scopes: ["prod"],
    runners: ["platform", "github_actions", "gitlab_ci"],
    overlaps: overlaps,
    pending: false,
  };
}

const PYPI = row({ name: "pypi", kind: "pypi", run_by: "github_actions", workflow: "publish.yml", stages: ["prod"], options: {}, legacy: false, overlay: "not_needed", overlay_name: null });

function mount(list: DeployTargetList, can = true, release = can) {
  return render(<DeployTargetsPanel projectId="p1" appId="a1" data={list} can={can} grants={{ "app.configure": can, "app.flow": can, "app.release": release, "app.sync": can, "org.manage": false, "project.manage": false, "team.manage": false, "secrets.view": false, "secrets.write": false, "secrets.delete": false, "secrets.token": false, "secrets.audit": false }} flow={{ defaultMode: "manual", scopes: ["dev", "prod"] }} />);
}

async function choose(label: string, option: string) {
  fireEvent.click(screen.getByRole("combobox", { name: label }));
  fireEvent.click(await screen.findByRole("option", { name: new RegExp(option) }));
}

describe("DeployTargetsPanel", () => {
  afterEach(() => {
    cleanup();
    search.value = "";
    vi.clearAllMocks();
  });

  it("lists every target with its kind, scopes, runner and overlay state", () => {
    mount(data([row({ overlay: "pending" }), PYPI], { dev: ["aws/lambda"], prod: ["aws/lambda", "pypi"] }));

    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(within(items[0]).getByText("aws/lambda", { selector: ".font-mono" })).toBeInTheDocument();
    expect(within(items[0]).getByText("AWS Lambda · aws/lambda")).toBeInTheDocument();
    expect(within(items[0]).getByText("All scopes")).toBeInTheDocument();
    expect(within(items[0]).getByText("Platform")).toBeInTheDocument();
    expect(within(items[0]).getByText("Pending changes")).toBeInTheDocument();
    expect(within(items[1]).getByText("prod")).toBeInTheDocument();
    expect(within(items[1]).getByText("GitHub Actions · publish.yml")).toBeInTheDocument();
    expect(within(items[1]).getByText("No overlay")).toBeInTheDocument();
    expect(screen.getByText(/prod is served by aws\/lambda and pypi/)).toBeInTheDocument();
  });

  it("shows the target and runner brand icons", () => {
    const amplify = row({ name: "amplify-dev", kind: "aws/amplify", run_by: "jenkins", job: "stackin-frontend/deploy", overlay: "not_needed" });
    mount(data([amplify, PYPI]));

    const [first, second] = screen.getAllByRole("listitem");
    expect(within(first).getByRole("img", { name: "AWS Amplify" })).toBeInTheDocument();
    expect(within(first).getByRole("img", { name: "Jenkins" })).toBeInTheDocument();
    expect(within(second).getByRole("img", { name: "GitHub" })).toBeInTheDocument();
    expect(within(second).queryByRole("img", { name: "Jenkins" })).toBeNull();
  });

  it("keeps an app with one legacy target simple", () => {
    mount(data([row()]));

    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText("Applied")).toBeInTheDocument();
    expect(screen.queryByText(/is served by/)).toBeNull();
    expect(screen.getByRole("button", { name: "Add target" })).toBeEnabled();
  });

  it("offers Migrate name for a scope still under the old AWS name", async () => {
    const plan = { scope: "prod", old_prefix: "ap-acme-web-demo", new_prefix: "ap-acme-demo", targets: [{ target: "aws/lambda", kind: "aws/lambda", version: "1.2.3", old: { stack: "ap-acme-web-demo-prod" }, url: null }], dry_run: true };
    actions.migrateName.mockResolvedValueOnce({ ok: true, data: plan }).mockResolvedValueOnce({ ok: true, data: { ...plan, dry_run: false, job: "job-1", status: "queued" } });
    mount(data([row({ legacy_names: ["prod"] })]));

    expect(screen.getByText("Old name in prod")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Actions for aws/lambda" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Migrate name" }));
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));

    await waitFor(() => expect(actions.migrateName).toHaveBeenCalledWith("p1", "a1", "aws/lambda", "prod", true));
    expect(await screen.findByText("stack: ap-acme-web-demo-prod")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Migrate name" }));

    await waitFor(() => expect(actions.migrateName).toHaveBeenLastCalledWith("p1", "a1", "aws/lambda", "prod", false));
    expect(await screen.findByRole("status")).toHaveTextContent("job-1");
    expect(refresh).toHaveBeenCalled();
  });

  it("shows why Migrate name refuses and offers no way past it", async () => {
    actions.migrateName.mockResolvedValueOnce({ ok: false, error: "the old resources of aws/lambda in prod own the custom domain api.example.com" });
    mount(data([row({ legacy_names: ["prod"] })]));

    fireEvent.click(screen.getByRole("button", { name: "Actions for aws/lambda" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Migrate name" }));
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("api.example.com");
    expect(screen.queryByRole("button", { name: "Migrate name" })).toBeNull();
  });

  it("offers no Migrate name without app.release or an old name", async () => {
    mount(data([row()]));

    fireEvent.click(screen.getByRole("button", { name: "Actions for aws/lambda" }));
    await screen.findByRole("menuitem", { name: "Edit" });
    expect(screen.queryByRole("menuitem", { name: "Migrate name" })).toBeNull();
  });

  it("shows no actions to a role that cannot configure", () => {
    mount(data([row()]), false);

    expect(screen.queryByRole("button", { name: "Add target" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Actions for/ })).toBeNull();
  });

  it("leaves a target serving production to roles that can release", () => {
    mount(data([row({ name: "live", guarded: true }), row({ name: "preview", stages: ["dev"] })]), true, false);

    expect(screen.getByRole("button", { name: "Add target" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Actions for live" })).toBeNull();
    expect(screen.getByRole("button", { name: "Actions for preview" })).toBeInTheDocument();
  });

  it("says when there is no target", () => {
    mount(data([]));
    expect(screen.getByText(/No deploy target/)).toBeInTheDocument();
  });

  it("adds a CI target with scopes, then refreshes", async () => {
    actions.addDeployTarget.mockResolvedValue({ ok: true, data: data([row(), PYPI]) });
    mount(data([row()]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    await choose("Kind", "pypi");
    expect(screen.getByLabelText(/^Name/)).toHaveValue("pypi");
    fireEvent.click(screen.getByRole("button", { name: "prod" }));
    await choose("Runs on", "GitHub Actions");
    fireEvent.change(screen.getByLabelText(/^Workflow file/), { target: { value: "publish.yml" } });
    fireEvent.change(screen.getByLabelText(/^Version parameter/), { target: { value: "version" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add target" }));

    await waitFor(() => expect(actions.addDeployTarget).toHaveBeenCalledTimes(1));
    expect(actions.addDeployTarget).toHaveBeenCalledWith("p1", "a1", expect.objectContaining({ name: "pypi", kind: "pypi", run_by: "github_actions", stages: ["prod"], workflow: "publish.yml", version_parameter: "version", overlay: false }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("offers the overlay of a kind that has one and sends the choice", async () => {
    actions.addDeployTarget.mockResolvedValue({ ok: true, data: data([row()]) });
    mount(data([PYPI]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    const box = screen.getByRole("checkbox", { name: /Apply the aws\/lambda overlay/ });
    expect(box).toBeChecked();
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add target" }));

    await waitFor(() => expect(actions.addDeployTarget).toHaveBeenCalledWith("p1", "a1", expect.objectContaining({ kind: "aws/lambda", overlay: true })));
  });

  it("disables a kind whose plugin is not connected and says why", async () => {
    mount(data([row()]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    fireEvent.click(screen.getByRole("combobox", { name: "Kind" }));
    const option = await screen.findByRole("option", { name: /Vault/ });
    expect(option).toHaveAttribute("aria-disabled", "true");
    expect(option).toHaveTextContent("Connect Vault under Settings");
  });

  it("disables an overlay no plugin deploys and says so", async () => {
    mount(data([row()]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    fireEvent.click(screen.getByRole("combobox", { name: "Kind" }));
    const option = await screen.findByRole("option", { name: /aws\/amplify/ });
    expect(option).toHaveAttribute("aria-disabled", "true");
    expect(option).toHaveTextContent("No plugin deploys aws/amplify on this platform.");
  });

  it("refuses a second platform target of one kind on the same scope before asking the API", async () => {
    mount(data([row({ stages: ["dev", "prod"] })]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "second" } });
    fireEvent.click(screen.getByRole("button", { name: "prod" }));

    expect(screen.getByRole("alert")).toHaveTextContent(/also run by the platform for aws\/lambda and serves prod/);
    expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Add target" })).toBeDisabled();
    expect(actions.addDeployTarget).not.toHaveBeenCalled();
  });

  it("shows the API's refusal and keeps the dialog open", async () => {
    actions.addDeployTarget.mockResolvedValue({ ok: false, error: "pypi serves scope 'qa', which the app does not have" });
    mount(data([row()]));

    fireEvent.click(screen.getByRole("button", { name: "Add target" }));
    await choose("Kind", "pypi");
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add target" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("does not have");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("edits a target in the same dialog, locking its kind", async () => {
    actions.updateDeployTarget.mockResolvedValue({ ok: true, data: data([row(), PYPI]) });
    mount(data([row(), PYPI]));

    fireEvent.click(screen.getByRole("button", { name: "Actions for pypi" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Edit" }));

    expect(screen.getByRole("dialog")).toHaveTextContent("Edit pypi");
    expect(screen.getByRole("combobox", { name: "Kind" })).toBeDisabled();
    expect(screen.getByLabelText(/^Workflow file/)).toHaveValue("publish.yml");
    fireEvent.change(screen.getByLabelText(/^Workflow file/), { target: { value: "release.yml" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Save target" }));

    await waitFor(() => expect(actions.updateDeployTarget).toHaveBeenCalledWith("p1", "a1", "pypi", expect.objectContaining({ name: "pypi", workflow: "release.yml", stages: ["prod"] })));
  });

  it("asks before removing a target", async () => {
    actions.removeDeployTarget.mockResolvedValue({ ok: true, data: null });
    mount(data([row(), PYPI]));

    fireEvent.click(screen.getByRole("button", { name: "Actions for pypi" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Remove" }));
    expect(actions.removeDeployTarget).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Remove target" }));

    await waitFor(() => expect(actions.removeDeployTarget).toHaveBeenCalledWith("p1", "a1", "pypi"));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("applies the overlay of a target that lacks it through a manual run by default", async () => {
    actions.startChangeRun.mockResolvedValue({ ok: true, data: { id: "run1" } });
    mount(data([row({ overlay: "missing" })]));

    expect(screen.getByText("Overlay not applied")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Actions for aws/lambda" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Apply overlay" }));
    expect(screen.getByRole("radio", { name: "Manual" })).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByRole("button", { name: "Commit and open PR" }));

    await waitFor(() => expect(actions.startChangeRun).toHaveBeenCalledWith("p1", "a1", { mode: "manual", overlay: "aws/lambda", release: false, scope: null }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects/p1/apps/a1?run=run1"));
  });

  it("an automatic run can release and deploy to a scope", async () => {
    actions.startChangeRun.mockResolvedValue({ ok: true, data: { id: "run2" } });
    mount(data([row({ overlay: "missing" })]));

    fireEvent.click(screen.getByRole("button", { name: "Actions for aws/lambda" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Apply overlay" }));
    fireEvent.click(screen.getByRole("radio", { name: "Automatic" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Then release (patch)" }));
    await choose("Deploy scope", "prod");
    fireEvent.click(screen.getByRole("button", { name: "Apply and merge" }));

    await waitFor(() => expect(actions.startChangeRun).toHaveBeenCalledWith("p1", "a1", { mode: "automatic", overlay: "aws/lambda", release: true, scope: "prod" }));
  });

  it("pages the targets and keeps the page in the URL", () => {
    const targets = Array.from({ length: 13 }, (_, i) => row({ name: `target-${i + 1}` }));
    search.value = "targets_page=2";
    mount(data(targets));

    expect(screen.getAllByRole("listitem")).toHaveLength(3);
    expect(screen.getByText("11–13 of 13 targets")).toBeInTheDocument();
  });
});

