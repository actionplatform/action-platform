import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { APPS, finding, report } from "./fixtures";
import { SecurityView } from "./security-view";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1/security",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({
  scanProject: vi.fn(async () => ({ ok: true, data: null })),
  acceptRisk: vi.fn(async () => ({ ok: true, data: null })),
  fixPrompt: vi.fn(async () => ({ ok: true, data: "" })),
  openFixPr: vi.fn(),
  fixJob: vi.fn(),
}));

const base = finding().apps[0];
const merged = finding({ status: "fix_merged", apps: [{ ...base, status: "fix_merged", deploy_to: ["prod"], refs: [{ kind: "scope", name: "prod", version: "1.4.2" }] }] });
const released = finding({ status: "released", apps: [{ ...base, status: "released", release: "v1.5.0", deploy_to: ["prod"], refs: [{ kind: "scope", name: "prod", version: "1.4.2" }] }] });

function view(props: Partial<Parameters<typeof SecurityView>[0]> = {}) {
  return render(<SecurityView projectId="p1" report={report()} apps={APPS} weeks={[]} accepted={[]} filter="all" canScan={false} canAccept={false} canOpenPr {...props} />);
}

const detail = () => screen.getByRole("complementary", { name: "Vulnerability detail" });

describe("fix status", () => {
  afterEach(cleanup);

  it("asks for a release once the fix is merged", () => {
    view({ report: report({ items: [merged] }) });

    expect(within(detail()).getByRole("link", { name: /Fix merged · release it/ })).toHaveAttribute("href", "/projects/p1/apps/a1/releases/new");
    expect(detail()).toHaveTextContent("Fixed on the default branch. Cut a release, then deploy it to prod.");
    expect(screen.queryByRole("button", { name: /Open fix PR/ })).not.toBeInTheDocument();
    expect(within(screen.getAllByRole("table")[0]).getByText("Fix merged · not released")).toBeInTheDocument();
  });

  it("asks for a deploy once the fix is released", () => {
    view({ report: report({ items: [released] }) });

    expect(within(detail()).getByRole("link", { name: /Released · deploy to prod/ })).toHaveAttribute("href", "/projects/p1/apps/a1/deployments/new");
    expect(detail()).toHaveTextContent("Released in v1.5.0. Deploy it to prod.");
  });

  it("lists the history under Fixed and links it when nothing is open", () => {
    const summary = { ...report().summary, total: 0 };

    view({ report: report({ items: [], total: 0, summary, filters: { all: 0, prod: 0, fixable: 0, fixed: 2 } }) });

    expect(screen.getByRole("link", { name: "See 2 fixed" })).toHaveAttribute("href", "/projects/p1/security?filter=fixed");
    cleanup();
    const fixed = finding({ status: "fixed", fixed_at: "2026-11-27T10:00:00Z", apps: [{ ...base, status: "fixed" }] });
    view({ filter: "fixed", report: report({ items: [fixed], summary, filters: { all: 0, prod: 0, fixable: 0, fixed: 1 } }) });

    expect(within(screen.getByRole("group", { name: "Filter" })).getByRole("link", { name: "Fixed · 1" })).toHaveAttribute("aria-pressed", "true");
    expect(detail()).toHaveTextContent("Fixed in every scope that ran a vulnerable version.");
    expect(screen.queryByRole("button", { name: /Open fix PR/ })).not.toBeInTheDocument();
  });

  it("says a dev-only fix needed no deploy", () => {
    const summary = { ...report().summary, total: 0 };
    const fixed = finding({ status: "fixed", scope: "dev", in_production: false, fixed_at: "2026-11-27T10:00:00Z", apps: [{ ...base, status: "fixed" }] });
    view({ filter: "fixed", report: report({ items: [fixed], summary, filters: { all: 0, prod: 0, fixable: 0, fixed: 1 } }) });

    expect(detail()).toHaveTextContent("Fixed on the default branch. A dev dependency ships in no release, so no deploy was needed.");
  });
});
