import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { InstallationStatus, Owner } from "@/lib/host-access";
import { GitHubAppSetup, installNewUrl } from "./github-app-setup";
import { missingPermissions, pollDelay, setupState } from "./github-app-steps";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }), usePathname: () => "/connect/git" }));
vi.mock("./oauth-actions", () => ({ githubInstallationsVersion: vi.fn(async () => 1), disconnectHost: vi.fn(), removeOAuthApp: vi.fn(), saveOAuthApp: vi.fn() }));
vi.mock("./actions", () => ({}));

function row(account: string, status: InstallationStatus, extra: Partial<Owner> = {}): Owner {
  return { account, kind: "org", repositories: "all", administration: "write", contents: "write", actions: "write", canCreateRepos: true, configureUrl: `https://github.com/organizations/${account}/settings/installations/1`, status, ...extra };
}

const APP = { slug: "acme-platform", ownerAvatar: null, htmlUrl: "https://github.com/apps/acme-platform", installNewUrl: "https://github.com/apps/acme-platform/installations/new" };

describe("setupState", () => {
  it("starts at create without an app", () => {
    expect(setupState(false, []).step).toBe(1);
  });

  it("asks to install when the app has no installation", () => {
    expect(setupState(true, []).step).toBe(2);
  });

  it("asks to accept permissions when one installation is pending or suspended", () => {
    expect(setupState(true, [row("a", "installed_all"), row("b", "permissions_pending")]).step).toBe(3);
    expect(setupState(true, [row("a", "suspended")]).step).toBe(3);
  });

  it("verifies and completes once an installation is installed", () => {
    const state = setupState(true, [row("a", "installed_selected", { repositories: "selected" })]);

    expect(state.step).toBe(4);
    expect(state.complete).toBe(true);
  });
});

describe("pollDelay", () => {
  it("polls every 5 s, backs off to 30 s after 2 min and stops after 10 min", () => {
    expect(pollDelay(0)).toBe(5_000);
    expect(pollDelay(3 * 60_000)).toBe(30_000);
    expect(pollDelay(10 * 60_000)).toBeNull();
  });
});

describe("missingPermissions", () => {
  it("names the permissions below write", () => {
    expect(missingPermissions(row("a", "permissions_pending", { administration: "read", actions: "none" }))).toEqual(["administration", "actions"]);
  });
});

describe("installNewUrl", () => {
  it("falls back to the app's install page", () => {
    expect(installNewUrl({ slug: "x" })).toBe("https://github.com/apps/x/installations/new");
  });
});

describe("GitHubAppSetup", () => {
  afterEach(cleanup);

  it("marks the install step current with the install CTA when nothing is installed", () => {
    render(<GitHubAppSetup app={APP} installations={{ ok: true, installations: [] }} returnTo="/connect/git" />);
    const current = screen.getByRole("listitem", { current: "step" });

    expect(current).toHaveTextContent("Install on organization(s)");
    expect(screen.getByRole("link", { name: "Install on GitHub (opens GitHub)" })).toHaveAttribute("href", APP.installNewUrl);
    expect(screen.getAllByText("Not installed anywhere yet.").length).toBeGreaterThan(0);
  });

  it("sends a pending installation to its settings to accept the permissions", () => {
    render(<GitHubAppSetup app={APP} installations={{ ok: true, installations: [row("acme", "permissions_pending", { administration: "read" })] }} returnTo="/connect/git" />);

    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Accept permissions");
    expect(screen.getByText(/has not accepted the latest permissions: administration/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review permissions (opens GitHub)" })).toHaveAttribute("href", "https://github.com/organizations/acme/settings/installations/1");
  });

  it("explains a suspended installation", () => {
    render(<GitHubAppSetup app={APP} installations={{ ok: true, installations: [row("acme", "suspended")] }} returnTo="/connect/git" />);

    expect(screen.getByText(/An owner unsuspends it in the installation settings/)).toBeInTheDocument();
  });

  it("keeps completed steps when installations cannot be read", () => {
    render(<GitHubAppSetup app={APP} installations={{ ok: false, error: "rate limited" }} returnTo="/connect/git" />);

    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Verify");
    expect(screen.getByText(/Could not read installations: rate limited/)).toBeInTheDocument();
  });

  it("fails the create step when the app was deleted on GitHub", () => {
    render(<GitHubAppSetup app={APP} deleted installations={{ ok: true, installations: [] }} returnTo="/connect/git" />);

    expect(screen.getByRole("button", { name: "Create again" })).toBeInTheDocument();
    expect(screen.getByText("Failed")).toBeInTheDocument();
  });
});
