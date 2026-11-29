import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { APPS, finding, report } from "./fixtures";
import { SecurityView } from "./security-view";

const nav = vi.hoisted(() => ({ refresh: vi.fn(), params: new URLSearchParams("filter=prod") }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: nav.refresh }),
  usePathname: () => "/projects/p1/security",
  useSearchParams: () => nav.params,
}));
vi.mock("./actions", () => ({ scanProject: vi.fn(async () => ({ ok: true, data: null })), acceptRisk: vi.fn(async () => ({ ok: true, data: null })) }));

const weeks = [{ start: "2026-10-27", opened: 2, fixed: 1 }, { start: "2026-11-03", opened: 1, fixed: 2 }];

type Props = Partial<Parameters<typeof SecurityView>[0]>;

function view(props: Props = {}) {
  return render(<SecurityView projectId="p1" report={report()} apps={APPS} weeks={weeks} accepted={[]} filter="all" canScan canAccept {...props} />);
}

const second = finding({ id: "CVE-2026-31201", package: "axios", versions: ["1.6.8"], severity: "high", cvss: 7.5, apps: [{ app_id: "a3", name: "owline-frontend", status: "open", deploy_to: [], refs: [{ kind: "scope", name: "prod", version: "1.0.0" }], path: [], fix_pr: { number: 74, url: "https://github.com/o/r/pull/74" } }] });
const accepted = finding({ id: "CVE-2026-22540", package: "image-size", versions: ["1.1.1"], severity: "medium", in_production: false, fixed_in: null, accepted_risk: { reason: "pinned", until: "2026-12-31", by: "ana" }, apps: [{ app_id: "a2", name: "owline-app", status: "open", deploy_to: [], refs: [{ kind: "branch", name: "main" }], path: [], fix_pr: null }] });

describe("SecurityView", () => {
  beforeEach(() => { nav.params = new URLSearchParams("filter=prod"); });
  afterEach(cleanup);

  it("renders the rows in the order the API sent them with their rank", () => {
    view({ report: report({ items: [finding(), second, accepted] }) });
    const rows = within(screen.getAllByRole("table")[0]).getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("01starlette");
    expect(rows[1]).toHaveTextContent("02axios");
    expect(rows[2]).toHaveTextContent("03image-size");
  });

  it("shows the filter counts and marks the active filter", () => {
    view({ filter: "prod" });
    const group = screen.getByRole("group", { name: "Filter" });
    expect(within(group).getByRole("link", { name: "All · 7" })).toHaveAttribute("aria-pressed", "false");
    expect(within(group).getByRole("link", { name: "In production · 5" })).toHaveAttribute("aria-pressed", "true");
    expect(within(group).getByRole("link", { name: "Fix available · 6" })).toHaveAttribute("href", "/projects/p1/security?filter=fixable");
    expect(within(group).getByRole("link", { name: "All · 7" })).toHaveAttribute("href", "/projects/p1/security");
  });

  it("shows summary tiles", () => {
    view();
    const tiles = screen.getByRole("region", { name: "Summary" });
    expect(tiles).toHaveTextContent("In production5 of 7");
    expect(tiles).toHaveTextContent("Median time to fix4 days");
  });

  it("opens the detail of the clicked row", () => {
    view({ report: report({ items: [finding(), second] }) });
    const detail = () => screen.getByRole("complementary", { name: "Vulnerability detail" });
    expect(detail()).toHaveTextContent("CVE-2026-40112 · CVSS 9.1");
    expect(detail()).toHaveTextContent("fastapi 0.115.0");
    fireEvent.click(screen.getAllByRole("button", { name: /axios/ })[0]);
    expect(detail()).toHaveTextContent("CVE-2026-31201 · CVSS 7.5");
    expect(within(detail()).getByRole("link", { name: /Review PR #74/ })).toHaveAttribute("href", "https://github.com/o/r/pull/74");
    expect(within(detail()).queryByText("Dependency path")).not.toBeInTheDocument();
  });

  it("offers Open fix PR only to those who may open pull requests", () => {
    view();
    expect(screen.queryByRole("button", { name: /Open fix PR/ })).not.toBeInTheDocument();
    cleanup();
    view({ canOpenPr: true });
    expect(screen.getByRole("button", { name: /Open fix PR/ })).toBeEnabled();
  });

  it("says no compatible fix and tags accepted risk", () => {
    view({ report: report({ items: [accepted] }) });
    const detail = screen.getByRole("complementary", { name: "Vulnerability detail" });
    expect(detail).toHaveTextContent("No compatible fix");
    expect(detail).toHaveTextContent("Risk accepted until 31 Dec 2026");
    expect(within(detail).queryByRole("button", { name: "Accept risk…" })).not.toBeInTheDocument();
  });

  it("lets admins accept a risk and hides it from others", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Accept risk…" }));
    expect(screen.getByRole("dialog", { name: "Accept risk" })).toBeInTheDocument();
    cleanup();
    view({ canAccept: false });
    expect(screen.queryByRole("button", { name: "Accept risk…" })).not.toBeInTheDocument();
  });

  it("shows the by-app rows with scan problems and the trend with an accessible label", () => {
    view({ accepted: [accepted] });
    expect(screen.getByText("Scan problem: no lockfile found")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Vulnerabilities by app" })).getByText("prod v1.4.2")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Week of Oct 27: 2 opened, 1 fixed/ })).toBeInTheDocument();
    expect(screen.getByText(/1 accepted risk: image-size in owline-app, until 31 Dec 2026 — no compatible fix yet/)).toBeInTheDocument();
  });

  it("shows the last scan and Scan now to developers only", () => {
    view();
    expect(screen.getByText(/Last scan/)).toHaveTextContent("OSV · Dependabot");
    expect(screen.getByRole("button", { name: "Scan now" })).toBeEnabled();
    cleanup();
    view({ canScan: false });
    expect(screen.queryByRole("button", { name: "Scan now" })).not.toBeInTheDocument();
  });

  describe("empty states", () => {
    it("offers Scan now when never scanned", () => {
      view({ report: report({ scanned_at: null, items: [] }), apps: [], weeks: [] });
      expect(screen.getByText("Not scanned yet")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Scan now" })).toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Summary" })).not.toBeInTheDocument();
    });

    it("withholds Scan now from viewers when never scanned", () => {
      view({ report: report({ scanned_at: null, items: [] }), canScan: false });
      expect(screen.queryByRole("button", { name: "Scan now" })).not.toBeInTheDocument();
    });

    it("says it is scanning", () => {
      view({ report: report({ scanned_at: null, scanning: true, items: [] }) });
      expect(screen.getAllByText("Scanning…").length).toBeGreaterThan(0);
      expect(screen.queryByRole("button", { name: "Scan now" })).not.toBeInTheDocument();
    });

    it("disables the button while a scan runs over existing results", () => {
      view({ report: report({ scanning: true }) });
      expect(screen.getByRole("button", { name: "Scanning…" })).toBeDisabled();
    });

    it("celebrates a clean project and keeps the by-app table", () => {
      view({ report: report({ items: [], summary: { critical: 0, high: 0, medium: 0, low: 0, total: 0, in_production: 0, fixable: 0, median_days_to_fix: null } }) });
      expect(screen.getByText("No known vulnerabilities")).toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Summary" })).not.toBeInTheDocument();
      expect(screen.getByText("By app")).toBeInTheDocument();
    });
  });
});
