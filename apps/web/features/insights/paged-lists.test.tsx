import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ActiveDeployment, Timeline } from "@/lib/insights";
import { InProgressPanel } from "./in-progress";
import { TimelineView } from "./timeline";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));
vi.mock("./actions", () => ({ inProgress: vi.fn() }));

const many = <T,>(n: number, make: (i: number) => T) => Array.from({ length: n }, (_, i) => make(i + 1));

afterEach(() => {
  cleanup();
  search = "";
});

describe("TimelineView", () => {
  const data = {
    release: { tag: "v1.0.0", version: "1.0.0", source: "github", name: null, author: null, published_at: null, prerelease: false, url: null, sha: null, body: null },
    previous: null,
    pull_requests: many(23, (i) => ({ id: `pr${i}`, number: i, title: `change ${i}`, url: "https://example.com", head: "a", base: "b", author: null })),
    ci_runs: [],
    deployments: [],
  } as unknown as Timeline;

  it("pages the pull requests merged into the release", () => {
    search = "pulls_page=3";
    render(<TimelineView data={data} repositoryUrl={null} />);

    expect(screen.getByText("#23 change 23")).toBeInTheDocument();
    expect(screen.queryByText("#1 change 1")).toBeNull();
    expect(screen.getByText("21–23 of 23 pull requests")).toBeInTheDocument();
  });
});

describe("InProgressPanel", () => {
  const rows = many(12, (i) => ({ id: `d${i}`, project_id: "p", app_id: "a", target: `target-${i}`, version: null, stage: null, status: "running", started_at: null })) as unknown as ActiveDeployment[];

  it("pages the deployments in progress", () => {
    render(<InProgressPanel deployments={rows} />);

    expect(screen.getAllByTestId("in-progress-row")).toHaveLength(10);
    expect(screen.getByText("1–10 of 12 deployments")).toBeInTheDocument();
  });
});
