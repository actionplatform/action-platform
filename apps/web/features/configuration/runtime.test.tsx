import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Grants } from "@/lib/permissions";
import type { RuntimeRow } from "@/lib/v1";

const actions = vi.hoisted(() => ({ changeRuntime: vi.fn() }));
const push = vi.hoisted(() => vi.fn());
vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));

import { changeBlocker, optionLabel, problemsOf } from "./runtime";
import { RuntimeCard } from "./runtime-card";

const ALL: Grants = { "org.manage": true, "project.manage": true, "team.manage": true, "app.release": true, "app.configure": true, "app.flow": true, "app.sync": true, "secrets.view": true, "secrets.write": true, "secrets.delete": true, "secrets.token": true, "secrets.audit": true };
const VIEWER: Grants = { ...ALL, "app.configure": false, "app.flow": false, "app.release": false };

const declared = { id: "runtime.declared", ok: false, detail: "the repository declares Python 3.13, but platform.toml runs python3.12", level: "static", severity: "error", fix: "raise [project] runtime, or lower .python-version and requires-python", target: "aws/lambda" };

function view(patch: Partial<RuntimeRow> = {}): RuntimeRow {
  return {
    language: "python", configured: "python3.12", declared: "3.13", status: "mismatch",
    options: [{ id: "python3.12", language: "python", label: "Python 3.12", deprecates: "2028-10-31" }, { id: "python3.13", language: "python", label: "Python 3.13", deprecates: null }],
    targets: [{ name: "aws/lambda", kind: "aws/lambda", supported: null, status: "mismatch", checks: [declared, { ...declared, target: "aws/lambda-2" }] }],
    guarded_targets: [],
    ...patch,
  };
}

afterEach(() => { cleanup(); vi.clearAllMocks(); });

describe("runtime helpers", () => {
  it("lists each failed check once with its fix", () => {
    expect(problemsOf(view())).toEqual([{ detail: declared.detail, fix: declared.fix }]);
  });

  it("names the deprecation date in the option", () => {
    expect(optionLabel(view().options![0])).toBe("Python 3.12 · deprecated 2028-10-31");
  });

  it("leaves the runtime of a target serving production to roles that can release", () => {
    const developer: Grants = { ...ALL, "app.release": false, "project.manage": false };
    expect(changeBlocker(view({ guarded_targets: ["aws/lambda"] }), developer, "manual", "python3.13")).toMatch(/aws\/lambda serves a scope of criticality medium or above/);
    expect(changeBlocker(view({ guarded_targets: ["aws/lambda"] }), ALL, "manual", "python3.13")).toBeNull();
    expect(changeBlocker(view(), developer, "manual", "python3.13")).toBeNull();
  });

  it("refuses the current runtime, an empty one and a role that cannot change it", () => {
    expect(changeBlocker(view(), ALL, "manual", "python3.12")).toBe("python3.12 is the current runtime.");
    expect(changeBlocker(view(), ALL, "manual", " ")).toBe("Pick a runtime.");
    expect(changeBlocker(view(), VIEWER, "manual", "python3.13")).toBe("Your role cannot change the configuration.");
    expect(changeBlocker(view(), ALL, "automatic", "python3.13")).toBeNull();
  });
});

describe("RuntimeCard", () => {
  it("shows the current and declared versions with the status", () => {
    render(<RuntimeCard projectId="p1" appId="a1" can={ALL} view={view()} defaultMode="manual" />);
    expect(screen.getByText("Mismatch")).toBeTruthy();
    expect(screen.getByText("Current version").nextElementSibling?.textContent).toBe("python3.12");
    expect(screen.getByText("Repository declares").nextElementSibling?.textContent).toBe("3.13");
    expect(screen.getByText(declared.detail)).toBeTruthy();
  });

  it("starts the change run and opens it", async () => {
    actions.changeRuntime.mockResolvedValue({ ok: true, data: { id: "run1" } });
    render(<RuntimeCard projectId="p1" appId="a1" can={ALL} view={view({ configured: null, status: "unset" })} defaultMode="manual" />);
    fireEvent.click(screen.getByRole("button", { name: "Change and open PR" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects/p1/apps/a1?run=run1"));
    expect(actions.changeRuntime).toHaveBeenCalledWith("p1", "a1", "python3.13", "manual");
  });

  it("takes any runtime as text when no target lists them", () => {
    render(<RuntimeCard projectId="p1" appId="a1" can={ALL} view={view({ options: null })} defaultMode="automatic" />);
    expect((screen.getByLabelText("Runtime") as HTMLInputElement).value).toBe("python3.12");
  });

  it("hides the selector from a role that cannot configure", () => {
    render(<RuntimeCard projectId="p1" appId="a1" can={VIEWER} view={view()} defaultMode="manual" />);
    expect(screen.queryByRole("button", { name: /Change and/ })).toBeNull();
  });
});
