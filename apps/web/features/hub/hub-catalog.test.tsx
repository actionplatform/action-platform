import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { HubItemRow } from "@/lib/api/hub";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/hub",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({ publishPackage: vi.fn(), previewInstall: vi.fn(), installItem: vi.fn(), yankVersion: vi.fn() }));

import { HubCatalog } from "./hub-catalog";
import { ScoreBadge } from "./score-badge";

function item(over: Partial<HubItemRow>): HubItemRow {
  return { id: "i", kind: "skill", scope: "organization", slug: "s", name: "Skill", description: "A skill", tags: [], project_id: null, app_id: null, created_by: null, created_at: "2026-01-01T00:00:00Z", latest: "1.2.0", quality_score: 92, targets: ["claude"], ...over };
}

const items = [
  item({ id: "a", name: "Review helper", kind: "skill", quality_score: 92 }),
  item({ id: "b", name: "Deploy plugin", kind: "plugin", quality_score: 75, targets: ["claude", "codex"] }),
  item({ id: "c", name: "Logo pack", kind: "asset", quality_score: 60, targets: ["chatgpt"] }),
];

describe("HubCatalog", () => {
  afterEach(cleanup);

  it("lists every package with counts on the tabs", () => {
    render(<HubCatalog items={items} />);
    expect(screen.getByRole("heading", { name: "Registry" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /All\s*3/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: /Skills\s*1/ })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /, (Skill|Plugin|Asset)$/ })).toHaveLength(3);
  });

  it("shows only the packages of the chosen kind", () => {
    render(<HubCatalog items={items} />);
    fireEvent.click(screen.getByRole("tab", { name: /Plugins/ }));
    const links = screen.getAllByRole("link", { name: /, (Skill|Plugin|Asset)$/ });
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute("href", "/hub/b");
    expect(screen.getByRole("status")).toHaveTextContent("1 result");
  });

  it("filters by search and offers to clear when nothing matches", () => {
    render(<HubCatalog items={items} />);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzz" } });
    expect(screen.getByText("No packages found")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getAllByRole("link", { name: /, (Skill|Plugin|Asset)$/ })).toHaveLength(3);
  });

  it("offers Export for export-only targets and Install otherwise", () => {
    render(<HubCatalog items={items} />);
    expect(within(screen.getByRole("link", { name: "Logo pack, Asset" })).getByText("Export")).toBeInTheDocument();
    expect(within(screen.getByRole("link", { name: "Deploy plugin, Plugin" })).getByText("Install")).toBeInTheDocument();
  });

  it("shows the empty state when the API returned nothing", () => {
    render(<HubCatalog items={[]} />);
    expect(screen.getByText("Nothing published yet")).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).toBeNull();
  });
});

describe("ScoreBadge", () => {
  afterEach(cleanup);

  it("labels 90 and above Excellent", () => {
    render(<ScoreBadge score={92} />);
    const badge = screen.getByLabelText("Score 92, Excellent");
    expect(badge).toHaveAttribute("data-band", "excellent");
    expect(badge.className).toContain("text-status-ok");
  });

  it("labels 70 to 89 Good", () => {
    render(<ScoreBadge score={75} />);
    const badge = screen.getByLabelText("Score 75, Good");
    expect(badge).toHaveAttribute("data-band", "good");
    expect(badge.className).toContain("text-status-run");
  });

  it("says Not scored without a score", () => {
    render(<ScoreBadge score={null} />);
    expect(screen.getByText("Not scored")).toBeInTheDocument();
  });
});
