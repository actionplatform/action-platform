import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Pipelines } from "@/lib/ci-kinds";
import { PipelinesTable } from "./pipelines-table";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1/apps/a1",
  useSearchParams: () => new URLSearchParams(),
}));

const data: Pipelines = {
  kind: "jenkins",
  jobs: [{ name: "team/demo/main", kind: "ci", label: "CI" }],
  runs: [],
  errors: [],
  total: 0,
  page: 1,
  per: 10,
};

afterEach(cleanup);

describe("PipelinesTable header", () => {
  it("keeps both filters as direct children of one wrapping row that can grow", () => {
    render(<PipelinesTable page={{ items: [], total: 0, page: 1, per: 10 }} base="/b" data={data} job="" status="" connectHref={null} />);
    const job = screen.getByRole("combobox", { name: "Job" });
    const status = screen.getByRole("combobox", { name: "Status" });
    expect(job.parentElement).toBe(status.parentElement);
    const row = job.parentElement as HTMLElement;
    expect(row.className).toContain("flex-wrap");
    expect(row.className).toContain("[&>*]:min-h-9");
    expect(row.className).not.toContain("[&>*]:h-9");
  });
});
