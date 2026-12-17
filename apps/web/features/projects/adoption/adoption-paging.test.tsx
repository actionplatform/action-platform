import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, refresh: vi.fn() }),
  usePathname: () => "/projects/p1/adoption",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("@/features/ai", () => ({ AiSuggestion: () => null, AiUnavailable: () => null }));
vi.mock("./adoption-prompt", () => ({ AdoptionPromptButton: () => null }));

import type { AdoptionRow, InstallResult } from "./model";
import { ChooseStep, OpenStep, Results, ReviewStep } from "./steps";

const row = (n: number): AdoptionRow => ({ app_id: `a${n}`, name: `app-${n}`, registry_id: `r${n}`, state: "missing" }) as AdoptionRow;
const rows = Array.from({ length: 12 }, (_, i) => row(i + 1));
const installed = Array.from({ length: 12 }, (_, i) => ({ ...row(i + 100), state: "installed" }) as AdoptionRow);
const result = (n: number): InstallResult => ({ app_id: `a${n}`, name: `app-${n}`, state: "missing", skipped: false, reason: null, plan: null, pull_request: null }) as unknown as InstallResult;
const results = Array.from({ length: 12 }, (_, i) => result(i + 1));

function choose() {
  return render(<ChooseStep projectId="p1" rows={rows} installed={installed} picked={new Set()} canManage checking={false} onToggle={vi.fn()} onAll={vi.fn()} onCheck={vi.fn()} />);
}

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("Adoption paging", () => {
  it("pages the apps to adopt and the apps already on the platform apart", () => {
    nav.search = "apps_page=2&installed_page=1";
    choose();
    expect(screen.getByText("11–12 of 12 apps")).toBeInTheDocument();
    expect(screen.getByText("1–10 of 12 apps")).toBeInTheDocument();
  });

  it("clamps a page past the end", () => {
    nav.search = "apps_page=9";
    choose();
    expect(screen.getByText("11–12 of 12 apps")).toBeInTheDocument();
  });

  it("writes the page of the apps list to the URL", () => {
    choose();
    fireEvent.click(screen.getAllByRole("button", { name: "Next page" })[0]);
    expect(nav.replace).toHaveBeenCalledWith("/projects/p1/adoption?apps_page=2", { scroll: false });
  });

  it("pages the plans to open", () => {
    render(<OpenStep plans={results} />);
    expect(screen.getByText("1–10 of 12 plans")).toBeInTheDocument();
  });

  it("pages the review cards nine at a time", () => {
    render(<ReviewStep projectId="p1" jobId="j1" run={{ dry_run: true, branch: "chore/platform", apps: results, opened: 0, skipped: 0, failed: 0 }} />);
    expect(screen.getByText("1–9 of 12 plans")).toBeInTheDocument();
  });

  it("pages the results", () => {
    nav.search = "results_page=2";
    render(<Results run={{ dry_run: false, branch: "chore/platform", apps: results, opened: 12, skipped: 0, failed: 0 }} />);
    expect(screen.getByText("11–12 of 12 apps")).toBeInTheDocument();
  });
});
