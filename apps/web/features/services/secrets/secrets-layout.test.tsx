import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SecretsLayout, type SecretsAccess } from "./secrets-layout";

const path = vi.hoisted(() => ({ value: "/projects/p1/apps/a1/services/secrets" }));
vi.mock("next/navigation", () => ({ usePathname: () => path.value, useRouter: () => ({ push: vi.fn() }) }));

const ROOT = "/projects/p1/apps/a1/services/secrets";
const FULL: SecretsAccess = { write: true, token: true, audit: true, backend: true, hasScopes: true };

const show = (access: Partial<SecretsAccess> = {}, count: number | null = 18) =>
  render(<SecretsLayout projectId="p1" projectName="web" appId="a1" appName="web-api" count={count ?? undefined} access={{ ...FULL, ...access }}>content</SecretsLayout>);

afterEach(() => {
  cleanup();
  path.value = ROOT;
});

describe("SecretsLayout", () => {
  it("shows the breadcrumb with Services as a way back to the catalog", () => {
    show();

    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });

    expect(crumbs).toHaveTextContent("Projects/web/web-api/Services/Secrets");
    expect(screen.getByRole("link", { name: "Services" })).toHaveAttribute("href", "/projects/p1/apps/a1/services");
    expect(screen.getByRole("heading", { name: "Secrets" })).toBeInTheDocument();
    expect(screen.getByText("Enabled")).toBeInTheDocument();
    expect(screen.getByText("Manage secrets for web-api across scopes.")).toBeInTheDocument();
  });

  it("counts the secrets in the first tab", () => {
    show();

    expect(screen.getByRole("tab", { name: /^Secrets/ })).toHaveTextContent("Secrets(18)");
  });

  it("leaves the count out when it is unknown", () => {
    show({}, null);

    expect(screen.getByRole("tab", { name: /^Secrets/ })).not.toHaveTextContent("(");
  });

  it("offers New secret on the Secrets tab to who can write", () => {
    show();

    expect(screen.getByRole("link", { name: /New secret/ })).toHaveAttribute("href", `${ROOT}/new`);
    expect(screen.queryByRole("link", { name: /New token/ })).toBeNull();
  });

  it("hides New secret from who cannot write", () => {
    show({ write: false });

    expect(screen.queryByRole("link", { name: /New secret/ })).toBeNull();
  });

  it("follows the tab: New token on Runtime tokens", () => {
    path.value = `${ROOT}/runtime-tokens`;
    show();

    expect(screen.getByRole("link", { name: /New token/ })).toHaveAttribute("href", `${ROOT}/runtime-tokens?new=1`);
    expect(screen.queryByRole("link", { name: /New secret/ })).toBeNull();
  });

  it("disables New token while the app has no scope", () => {
    path.value = `${ROOT}/runtime-tokens`;
    show({ hasScopes: false });

    expect(screen.getByRole("button", { name: /New token/ })).toBeDisabled();
  });

  it("has no primary action on the Access log", () => {
    path.value = `${ROOT}/access-log`;
    show();

    expect(screen.getByRole("tab", { name: "Access log" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("link", { name: /New / })).toBeNull();
  });

  it("hides the Access log tab from who cannot audit", () => {
    show({ audit: false });

    expect(screen.queryByRole("tab", { name: "Access log" })).toBeNull();
  });

  it("has a Settings tab with no primary action", () => {
    path.value = `${ROOT}/settings`;
    show();

    expect(screen.getByRole("tab", { name: "Settings" })).toHaveAttribute("href", `${ROOT}/settings`);
    expect(screen.getByRole("tab", { name: "Settings" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("link", { name: /New / })).toBeNull();
  });
});
