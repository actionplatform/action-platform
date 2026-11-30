import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { policyOf, previewOf } from "./fixtures";
import { PolicyEditor } from "./policy-editor";

const savePolicies = vi.fn();
const dropOverride = vi.fn();
vi.mock("./actions", () => ({
  savePolicies: (...args: unknown[]) => savePolicies(...args),
  dropOverride: (...args: unknown[]) => dropOverride(...args),
}));

const people = [{ user_id: "u1", name: "Fernando" }, { user_id: "u2", name: "Ana" }];
const projects = [{ id: "p1", name: "stackin-core" }];

function row(name: string) {
  return within(screen.getByRole("switch", { name: `Require approval: ${name}` }).closest("li")!);
}

describe("PolicyEditor", () => {
  afterEach(() => { cleanup(); savePolicies.mockReset(); dropOverride.mockReset(); });

  it("lists the eight actions, every one held by the platform", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    const switches = screen.getAllByRole("switch", { name: /^Require approval/ });
    expect(switches).toHaveLength(8);
    for (const s of switches) expect(s).toBeEnabled();
    expect(screen.queryByText("Not enforced yet")).toBeNull();
  });

  it("switches on a release, merge, team or settings approval and resolves its approvers", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    for (const name of ["Release", "Merge to the default branch", "Team membership changes", "App settings changes"]) {
      const toggle = screen.getByRole("switch", { name: `Require approval: ${name}` });
      fireEvent.click(toggle);
      expect(toggle).toHaveAttribute("aria-checked", "true");
      expect(row(name).getByText(/Resolves to 1 person: Fernando/)).toBeInTheDocument();
      expect(row(name).getByText(/A request expires after/)).toBeInTheDocument();
    }
  });

  it("groups the projects that resolve alike behind a collapsed summary the switch does not share", () => {
    const preview = [previewOf(), previewOf({ project_id: "p2", project_name: "ops" }), previewOf({ project_id: "p3", project_name: "orphan", team: null, actions: previewOf().actions.map((a) => ({ ...a, approvers: [], count: 0, escalated: true, sole_approver: false, text: "No team owns this project.", warnings: [{ code: "escalated", message: "escalated", role: null }, { code: "no_people", message: "Nobody to escalate to.", role: null }] })) })];
    render(<PolicyEditor policy={policyOf()} preview={preview} projects={projects} people={people} project={null} />);
    const critical = row("Deploy to critical scopes");
    const shared = critical.getByRole("button", { name: "2 projects · 1 eligible approver: Fernando" });
    const orphan = critical.getByRole("button", { name: /1 project · No eligible approver · escalated to owners and admins · 1 warning/ });
    expect(shared).toHaveAttribute("aria-expanded", "false");
    const details = document.getElementById(shared.getAttribute("aria-controls")!)!;
    expect(details).not.toBeVisible();

    fireEvent.click(shared);
    expect(shared).toHaveAttribute("aria-expanded", "true");
    expect(details).toBeVisible();
    expect(within(details).getByText("stackin-core, ops")).toBeInTheDocument();
    expect(within(details).getByText("Only Fernando can approve, so they also approve their own requests.")).toBeInTheDocument();
    expect(orphan).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("switch", { name: "Require approval: Deploy to critical scopes" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("status")).toBeEmptyDOMElement();

    fireEvent.click(shared);
    expect(shared).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("switch", { name: "Require approval: Deploy to critical scopes" })).toHaveAttribute("aria-checked", "true");
  });

  it("keeps a group open while the rule it previews is edited", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf(), previewOf({ project_id: "p2", project_name: "ops" })]} projects={projects} people={people} project={null} />);
    const critical = row("Deploy to critical scopes");
    fireEvent.click(critical.getByRole("button", { name: "2 projects · 1 eligible approver: Fernando" }));
    fireEvent.click(critical.getByRole("button", { name: "More approvals" }));
    expect(critical.getByRole("button", { name: /2 projects · 1 eligible approver: Fernando · 1 warning/ })).toHaveAttribute("aria-expanded", "true");
  });

  it("recomputes the preview of an unsaved change and saves it", async () => {
    savePolicies.mockImplementation(async (_p, change) => ({ ok: true, data: { ...policyOf(), actions: policyOf().actions.map((a) => ({ ...a, ...change.actions.find((c: { action: string }) => c.action === a.action) })) } }));
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    const critical = row("Deploy to critical scopes");
    fireEvent.click(critical.getByRole("button", { name: "More approvals" }));
    expect(screen.getByRole("status")).toHaveTextContent("Unsaved changes");
    expect(critical.getByText(/Needs 2 approvals but only 1 person can approve/)).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Applies to" })).toBeDisabled();

    fireEvent.click(critical.getByRole("button", { name: "Remove Maintainers" }));
    expect(critical.getByText("No approver selected: requests for this action could never be approved.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(savePolicies).toHaveBeenCalled());
    const [project, body] = savePolicies.mock.calls[0];
    expect(project).toBeNull();
    expect(body.actions.find((a: { action: string }) => a.action === "deploy_critical")).toMatchObject({ enabled: true, required: 2, roles: [] });
    expect(await screen.findByText(/Saved. New requests follow this policy/)).toBeInTheDocument();
  });

  it("discards back to what is saved", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    fireEvent.click(screen.getByRole("switch", { name: "Require approval: Rollback" }));
    expect(screen.getByRole("switch", { name: "Require approval: Rollback" })).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.getByRole("switch", { name: "Require approval: Rollback" })).toHaveAttribute("aria-checked", "false");
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
  });

  it("toggles the rules", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    const self = screen.getByRole("switch", { name: "The requester cannot approve their own request" });
    fireEvent.click(self);
    expect(self).toHaveAttribute("aria-checked", "false");
    expect(row("Deploy to critical scopes").queryByText(/also approve their own requests/)).toBeNull();
    expect(screen.getByRole("switch", { name: "E-mail the approvers when a request opens" })).toHaveAttribute("aria-checked", "true");
  });

  it("is read only without can_edit", () => {
    render(<PolicyEditor policy={policyOf({ can_edit: false })} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    for (const s of screen.getAllByRole("switch")) expect(s).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.getByRole("button", { name: "Remove Maintainers" })).toBeDisabled();
    expect(screen.getByText(/Read only/)).toBeInTheDocument();
  });

  it("deletes a project's override after confirming on the page", async () => {
    dropOverride.mockResolvedValue({ ok: true, data: null });
    render(<PolicyEditor policy={policyOf({ project_id: "p1", source: "project", overridden: true })} preview={[previewOf({ source: "project" })]} projects={projects} people={people} project="p1" />);
    fireEvent.click(screen.getByRole("button", { name: "Delete override" }));
    expect(dropOverride).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Delete override" }));
    await waitFor(() => expect(dropOverride).toHaveBeenCalledWith("p1"));
  });

  it("names the projects that keep their own policy on the organization's", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf(), previewOf({ project_id: "p2", project_name: "ops", source: "project" })]} projects={projects} people={people} project={null} />);
    expect(screen.getByText(/Keep their own policy, so this one does not apply to them: ops/)).toBeInTheDocument();
  });

  it("locks in project scope what would relax the organization's policy", () => {
    const floor = { action: "release" as const, enabled: true, required: 2, roles: ["maintainer" as const], member_ids: [], expires_hours: null };
    const policy = policyOf({ project_id: "p1", source: "project", overridden: true, organization: { rules: { email_approvers: false, no_self_approval: true }, actions: [floor] }, ineffective: ["release.enabled"] }, ["deploy_critical", "release"]);
    const actions = policy.actions.map((a) => (a.action === "release" ? { ...a, required: 2 } : a));
    render(<PolicyEditor policy={{ ...policy, actions }} preview={[previewOf({ source: "project" })]} projects={projects} people={people} project="p1" />);

    const release = row("Release");
    expect(screen.getByRole("switch", { name: "Require approval: Release" })).toBeDisabled();
    expect(release.getByText(/Set by the organization policy/)).toBeInTheDocument();
    expect(release.getByRole("button", { name: "Fewer approvals" })).toBeDisabled();
    expect(release.getByRole("button", { name: "More approvals" })).toBeEnabled();
    expect(screen.getByRole("switch", { name: "Require approval: Rollback" })).toBeEnabled();

    expect(screen.getByRole("switch", { name: "The requester cannot approve their own request" })).toBeDisabled();
    expect(screen.getByRole("switch", { name: "E-mail the approvers when a request opens" })).toBeEnabled();
    expect(screen.getByText("Set by the organization policy, so not applied here: release.enabled.")).toBeInTheDocument();
  });

  it("locks nothing for the organization's own policy", () => {
    render(<PolicyEditor policy={policyOf()} preview={[previewOf()]} projects={projects} people={people} project={null} />);
    expect(screen.queryByText(/Set by the organization policy/)).toBeNull();
    for (const s of screen.getAllByRole("switch")) expect(s).toBeEnabled();
  });
});
