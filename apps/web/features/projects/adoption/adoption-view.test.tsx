import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { AdoptionView } from "./adoption-view";
import { type AdoptionRow, checkedAgo, stateLabel, toOpen } from "./model";

const plan = (extra: Record<string, unknown> = {}) => ({ type: "web", language: "python", ci: "github", detected_ci: [], created: ["platform.toml"], kept: ["pyproject.toml"], warnings: [], version: "1.4.0", version_source: "tag v1.4.0", base: "main", branch: "chore/platform", ...extra });
const result = (name: string, extra: Record<string, unknown> = {}) => ({ app_id: `a-${name}`, name, state: "missing", skipped: false, reason: null, pull_request: null, plan: plan(), ...extra });
const startInstall = vi.fn<(...args: unknown[]) => Promise<{ ok: true; data: { job: string } }>>(async () => ({ ok: true, data: { job: "j1" } }));
const installJob = vi.fn<(...args: unknown[]) => Promise<{ ok: true; data: { status: string; result: unknown; error: string | null } }>>(async () => ({ ok: true, data: { status: "queued", result: null, error: null } }));
const adoptionPrompt = vi.fn<(...args: unknown[]) => Promise<{ ok: true; data: string }>>(async () => ({ ok: true, data: "# Install the platform on shop\n" }));
vi.mock("./actions", () => ({
  adoptionPrompt: (...args: unknown[]) => adoptionPrompt(...args),
  startInstall: (...args: unknown[]) => startInstall(...args),
  installJob: (...args: unknown[]) => installJob(...args),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }), usePathname: () => "/x", useSearchParams: () => new URLSearchParams() }));

const row = (name: string, state: string, extra: Partial<AdoptionRow> = {}): AdoptionRow => ({ app_id: `a-${name}`, name, registry_id: `r-${name}`, state, ...extra });

const rows = [
  row("shop", "missing", { language: "python", ci: "github", version: "1.4.0" }),
  row("site", "pr_open", { pull_request: { number: 7, url: "https://code.example/pr/7" } }),
  row("docs", "failed", { reason: "unknown language: pick one" }),
  row("done", "installed"),
  row("new", "unchecked"),
];

describe("stateLabel", () => {
  it("names every state the way the issue asks", () => {
    expect(stateLabel(rows[0]).label).toBe("no platform.toml");
    expect(stateLabel(rows[1]).label).toBe("install PR #7 open");
    expect(stateLabel(rows[2]).label).toBe("failed: unknown language: pick one");
    expect(stateLabel(rows[3]).label).toBe("installed");
    expect(stateLabel(rows[4]).label).toBe("not checked");
    expect(stateLabel({ state: "update" }).label).toBe("settings change");
    expect(stateLabel({ state: "pr_open", change: "update", pull_request: { number: 3 } }).label).toBe("settings PR #3 open");
  });
});

describe("checkedAgo", () => {
  const now = Date.parse("2026-11-29T12:00:00Z");
  it("says how long ago, in the coarsest unit that fits", () => {
    expect(checkedAgo(null, now)).toBeNull();
    expect(checkedAgo("2026-11-29T11:59:40Z", now)).toBe("checked just now");
    expect(checkedAgo("2026-11-29T11:55:00Z", now)).toBe("checked 5 min ago");
    expect(checkedAgo("2026-11-29T09:00:00Z", now)).toBe("checked 3 h ago");
    expect(checkedAgo("2026-11-27T12:00:00Z", now)).toBe("checked 2 d ago");
  });
});

describe("toOpen", () => {
  it("keeps the apps whose dry run planned an install", () => {
    const plan = { type: "web", language: "python", ci: "github", detected_ci: [], created: ["platform.toml"], kept: [], warnings: [], version: "0.0.0", version_source: "default", base: "main", branch: "chore/platform" };
    const run = {
      dry_run: true,
      branch: "chore/platform",
      opened: 0,
      skipped: 1,
      failed: 1,
      apps: [
        { app_id: "a", name: "a", state: "missing", skipped: false, reason: null, pull_request: null, plan },
        { app_id: "b", name: "b", state: "installed", skipped: true, reason: null, pull_request: null, plan: null },
        { app_id: "c", name: "c", state: "failed", skipped: false, reason: "archived: the repository is read-only", pull_request: null, plan: null },
        { app_id: "d", name: "d", state: "update", skipped: false, reason: null, pull_request: null, plan: { ...plan, changes: [{ field: "type", from: "docs", to: "web" }] } },
      ],
    };
    expect(toOpen(run).map((a) => a.app_id)).toEqual(["a", "d"]);
    expect(toOpen(null)).toEqual([]);
  });
});

const types = [{ id: "web", label: "Web" }, { id: "library", label: "Library" }];

const view = (props: Partial<Parameters<typeof AdoptionView>[0]> = {}) => render(<AdoptionView projectId="p1" rows={rows} canManage options={{ types }} {...props} />);

const done = (value: unknown) => installJob.mockResolvedValue({ ok: true, data: { status: "done", result: value, error: null } });

describe("AdoptionView", () => {
  beforeAll(() => {
    Element.prototype.scrollIntoView = vi.fn();
  });

  afterEach(() => {
    cleanup();
    startInstall.mockClear();
    installJob.mockReset();
    installJob.mockResolvedValue({ ok: true, data: { status: "queued", result: null, error: null } });
  });

  it("shows when an app was last checked, in the list and in the installed section", () => {
    const at = new Date(Date.now() - 5 * 60_000).toISOString();
    view({ rows: [row("shop", "missing", { checked_at: at }), row("done", "installed", { checked_at: at })] });
    expect(screen.getAllByText(/checked 5 min ago/)).toHaveLength(2);
    expect(screen.queryByText(/Not checked yet/)).toBeNull();
  });

  it("keeps installed and PR-open apps in their own section, each with a check", () => {
    view();
    expect(screen.getByText("shop")).toBeInTheDocument();
    expect(screen.getByText("Already on the platform · 2")).toBeInTheDocument();
    expect(screen.getByText("site")).toBeInTheDocument();
    expect(screen.getByText("done")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /pull request/i })).toHaveAttribute("href", "https://code.example/pr/7");
    expect(screen.queryByRole("checkbox", { name: "Select site" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Check done again" }));
    expect(startInstall).toHaveBeenCalledWith("p1", { apps: ["a-done"], code: "platform", dry_run: true });
  });

  it("shows a failure that settings cannot fix disabled with its reason", () => {
    view({ rows: [...rows, row("old", "failed", { reason: "archived: the repository is read-only" })] });
    expect(screen.getByRole("checkbox", { name: "Select old" })).toBeDisabled();
    expect(screen.getByText("failed: archived: the repository is read-only")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Select shop" })).toBeChecked();
  });

  it("lets a language failure be picked, and holds it in Settings until a language is chosen", () => {
    view();
    const box = screen.getByRole("checkbox", { name: "Select docs" });
    expect(box).toBeEnabled();
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("note")).toHaveTextContent("Pick one, or none");
    expect(screen.getByRole("button", { name: /preview plans/i })).toBeDisabled();
    fireEvent.click(screen.getByRole("combobox", { name: "Language for docs" }));
    fireEvent.click(screen.getByRole("option", { name: "No language" }));
    expect(screen.getByRole("button", { name: /preview plans/i })).toBeEnabled();
  });

  it("marks the current step and only opens a later one when it is valid", () => {
    view();
    expect(screen.getByRole("button", { name: /choose apps/i })).toHaveAttribute("aria-current", "step");
    expect(screen.getByRole("button", { name: /review plans/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /open pull requests/i })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("button", { name: /settings/i })).toHaveAttribute("aria-current", "step");
    expect(screen.getByRole("button", { name: /choose apps/i })).toBeEnabled();
  });

  it("cannot continue with nothing selected", () => {
    view();
    fireEvent.click(screen.getByRole("checkbox", { name: "Select shop" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Select new" }));
    expect(screen.getByRole("button", { name: /continue to settings/i })).toBeDisabled();
  });

  it("prefills each app's settings from what the check detected", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("combobox", { name: "Language for shop" })).toHaveTextContent("python");
    expect(screen.getByRole("combobox", { name: "CI for shop" })).toHaveTextContent("GitHub Actions");
    expect(screen.getByRole("combobox", { name: "Language for new" })).toHaveTextContent("Detect language");
    expect(screen.queryByText("Language for docs")).toBeNull();
  });

  it("sends each app's own settings in the dry run and in the real run", async () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    fireEvent.click(screen.getByRole("combobox", { name: "Type for shop" }));
    fireEvent.click(screen.getByRole("option", { name: "Library" }));
    fireEvent.click(screen.getByRole("combobox", { name: "Language for new" }));
    fireEvent.click(screen.getByRole("option", { name: "kotlin" }));
    done({ dry_run: true, branch: "chore/platform", opened: 0, skipped: 0, failed: 0, apps: [result("shop", { plan: plan({ type: "library" }) }), result("new", { plan: plan({ language: "kotlin" }) })] });
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(1));
    expect(startInstall).toHaveBeenLastCalledWith("p1", {
      apps: [
        { app_id: "a-shop", type: "library", language: "python", ci: "github" },
        { app_id: "a-new", type: "web", language: "kotlin", ci: null },
      ],
      code: "platform",
      dry_run: true,
    });

    await waitFor(() => expect(screen.getByRole("button", { name: /^continue$/i })).toBeEnabled(), { timeout: 4000 });
    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    fireEvent.click(screen.getByRole("button", { name: "Open 2 pull requests" }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(2));
    expect(startInstall).toHaveBeenLastCalledWith("p1", {
      apps: [
        { app_id: "a-shop", type: "library", language: "python", ci: "github" },
        { app_id: "a-new", type: "web", language: "kotlin", ci: null },
      ],
      code: "platform",
      dry_run: false,
    });
  }, 15000);

  it("reviews each plan with created and kept files and its warnings, then links the pull requests", async () => {
    view({ only: "a-shop" });
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    done({ dry_run: true, branch: "chore/platform", opened: 0, skipped: 0, failed: 0, apps: [result("shop", { plan: plan({ warnings: ["Existing workflow ci.yml kept"] }) })] });
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));
    await screen.findByText("Existing workflow ci.yml kept", undefined, { timeout: 4000 });
    expect(screen.getByText("chore/platform → main")).toBeInTheDocument();
    expect(screen.getByText(/platform\.toml/)).toBeInTheDocument();
    expect(screen.getByText(/pyproject\.toml/)).toBeInTheDocument();
    expect(screen.getByText(/from tag v1\.4\.0/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    done({ dry_run: false, branch: "chore/platform", opened: 1, skipped: 0, failed: 0, apps: [result("shop", { state: "pr_open", pull_request: { number: 9, url: "https://code.example/pr/9" } })] });
    fireEvent.click(screen.getByRole("button", { name: "Open 1 pull request" }));
    const link = await screen.findByRole("link", { name: /open pull request/i }, { timeout: 4000 });
    expect(link).toHaveAttribute("href", "https://code.example/pr/9");
  }, 15000);

  it("copies the adoption prompt of a planned app from the review step", async () => {
    view({ only: "a-shop" });
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    done({ dry_run: true, branch: "chore/platform", opened: 0, skipped: 0, failed: 0, apps: [result("shop"), result("docs", { state: "failed", reason: "unknown language", plan: null })] });
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));
    const button = await screen.findByRole("button", { name: "Copy prompt" }, { timeout: 4000 });
    expect(screen.getAllByRole("button", { name: "Copy prompt" })).toHaveLength(1);
    expect(screen.getAllByText(/unknown language/)).toHaveLength(1);
    fireEvent.click(button);
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("Install the platform on shop");
    expect(adoptionPrompt).toHaveBeenCalledWith(expect.any(String), "a-shop", "j1");
  }, 15000);

  it("checks every app again with a dry run and says when it finished", async () => {
    view();
    done({ dry_run: true, branch: "chore/platform", opened: 0, skipped: 0, failed: 0, apps: [] });
    fireEvent.click(screen.getByRole("button", { name: "Check all again" }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(1));
    expect(startInstall).toHaveBeenLastCalledWith("p1", { apps: [], code: "platform", dry_run: true });
    expect(await screen.findByText("Check finished. The list shows what it found.", undefined, { timeout: 4000 })).toBeInTheDocument();
  }, 15000);

  it("checks one app again, including a failed one", async () => {
    view();
    installJob.mockResolvedValue({ ok: true, data: { status: "queued", result: null, error: null } });
    fireEvent.click(screen.getByRole("button", { name: "Check docs again" }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(1));
    expect(startInstall).toHaveBeenLastCalledWith("p1", { apps: ["a-docs"], code: "platform", dry_run: true });
    expect(screen.getByRole("status")).toHaveTextContent("Checking");
    expect(screen.getByRole("button", { name: "Check all again" })).toBeDisabled();
  });

  it("shows why a check failed", async () => {
    view();
    installJob.mockResolvedValue({ ok: true, data: { status: "failed", result: null, error: "worker lost" } });
    fireEvent.click(screen.getByRole("button", { name: "Check all again" }));
    expect(await screen.findByText(/The check failed: worker lost/, undefined, { timeout: 4000 })).toBeInTheDocument();
  }, 15000);

  it("keeps settings working for an app that becomes installable after a check", () => {
    const { rerender } = view();
    rerender(<AdoptionView projectId="p1" rows={[...rows, row("late", "missing", { language: "go" })]} canManage options={{ types }} />);
    fireEvent.click(screen.getByRole("checkbox", { name: "Select late" }));
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("combobox", { name: "Language for late" })).toHaveTextContent("go");
  });

  it("changes the settings of an installed app, sending only what changed, and opens the update", async () => {
    const installed = row("blog", "installed", { type: "library", language: "python", ci: "none" });
    view({ rows: [...rows, installed] });
    expect(screen.getByText("platform.toml: type library · language python · CI none")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "Select shop" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Select new" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Change the settings of blog" }));
    expect(screen.queryByRole("checkbox", { name: "Change the settings of done" })).not.toBeNull();
    expect(screen.queryByRole("checkbox", { name: "Change the settings of site" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("combobox", { name: "Type for blog" })).toHaveTextContent("Library");
    expect(screen.getByRole("combobox", { name: "CI for blog" })).toHaveTextContent("No CI files");
    expect(screen.getByText(/a change opens a pull request that updates its platform\.toml/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("combobox", { name: "Type for blog" }));
    fireEvent.click(screen.getByRole("option", { name: "Web" }));
    const changes = [{ field: "type", from: "library", to: "web" }];
    done({ dry_run: true, branch: "chore/platform", opened: 0, skipped: 0, failed: 0, apps: [result("blog", { state: "update", settings: { type: "library", language: "python", ci: "none" }, plan: plan({ created: [".code_quality/"], kept: ["platform.toml"], changes }) })] });
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(1));
    expect(startInstall).toHaveBeenLastCalledWith("p1", { apps: [{ app_id: "a-blog", type: "web" }], code: "platform", dry_run: true });
    const list = await screen.findByRole("list", { name: "Settings that change for blog" }, { timeout: 4000 });
    expect(list).toHaveTextContent("type library → web");
    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    expect(screen.getByText(/updates type/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open 1 pull request" }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(2));
    expect(startInstall).toHaveBeenLastCalledWith("p1", { apps: [{ app_id: "a-blog", type: "web" }], code: "platform", dry_run: false });
  }, 15000);

  it("sends an installed app with nothing changed bare, so its settings stay", async () => {
    view({ rows: [row("done", "installed")], only: "a-done" });
    expect(screen.getByRole("checkbox", { name: "Change the settings of done" })).toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    expect(screen.getByRole("combobox", { name: "Type for done" })).toHaveTextContent("Keep current");
    expect(screen.getByRole("combobox", { name: "Language for done" })).toHaveTextContent("Keep current");
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));
    await waitFor(() => expect(startInstall).toHaveBeenCalledTimes(1));
    expect(startInstall).toHaveBeenLastCalledWith("p1", { apps: [{ app_id: "a-done" }], code: "platform", dry_run: true });
  });

  it("hides the check buttons from a role that cannot manage projects", () => {
    view({ canManage: false });
    expect(screen.queryByRole("button", { name: "Check all again" })).toBeNull();
  });

  it("picks only the app it was opened for", () => {
    view({ only: "a-shop" });
    expect(screen.getByRole("checkbox", { name: "Select shop" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Select new" })).not.toBeChecked();
  });

  it("asks for a role that manages projects before installing", () => {
    view({ canManage: false });
    expect(screen.queryByRole("button", { name: /continue to settings/i })).toBeNull();
    expect(screen.getByText(/needs a role that manages projects/)).toBeInTheDocument();
  });
});
