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

function view(items: ReturnType<typeof finding>[]) {
  return render(<SecurityView projectId="p1" report={report({ items })} apps={APPS} weeks={[]} accepted={[]} filter="all" canScan={false} canAccept={false} canOpenPr={false} />);
}

describe("dependency scope", () => {
  afterEach(cleanup);

  it("marks a finding only dev dependencies pull in", () => {
    view([finding({ id: "CVE-2026-40001", package: "tinypool", scope: "dev", in_production: false })]);

    expect(within(screen.getAllByRole("table")[0]).getByText(/CVE-2026-40001 · transitive · dev only/)).toBeInTheDocument();
  });

  it("leaves a runtime finding unmarked", () => {
    view([finding()]);

    expect(within(screen.getAllByRole("table")[0]).queryByText(/dev only/)).not.toBeInTheDocument();
  });
});
