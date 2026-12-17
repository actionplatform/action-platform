import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CiHostActivity } from "@/lib/ci-kinds";
import { ArtifactsPanel } from "./artifacts-panel";
import { CiActivityView } from "./ci-activity";
import { TestsPanel } from "./tests-panel";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const many = <T,>(n: number, make: (i: number) => T) => Array.from({ length: n }, (_, i) => make(i + 1));

const readCiArtifacts = vi.fn();
const readCiTests = vi.fn();
vi.mock("./actions", () => ({ readCiArtifacts: (...a: unknown[]) => readCiArtifacts(...a), readCiTests: (...a: unknown[]) => readCiTests(...a) }));

afterEach(() => {
  cleanup();
  search = "";
  vi.clearAllMocks();
});

describe("ArtifactsPanel", () => {
  it("lists one page of artifacts and keeps the page in the URL", async () => {
    readCiArtifacts.mockResolvedValue({ ok: true, data: many(25, (i) => ({ path: `out/file-${i}.tgz`, size: i })) });
    search = "artifacts_page=2";
    render(<ArtifactsPanel projectId="p" appId="a" job="build" number={1} />);

    expect(await screen.findByText("out/file-11.tgz")).toBeInTheDocument();
    expect(screen.queryByText("out/file-1.tgz")).toBeNull();
    expect(screen.getByText("11–20 of 25 artifacts")).toBeInTheDocument();
  });
});

describe("TestsPanel", () => {
  it("pages the failed tests", async () => {
    readCiTests.mockResolvedValue({ ok: true, data: { total: 40, passed: 15, failed: 25, skipped: 0, failures: many(25, (i) => ({ name: `case-${i}`, className: "Suite", message: "", stack: "" })) } });
    render(<TestsPanel projectId="p" appId="a" job="build" number={1} />);

    expect(await screen.findByText("case-10")).toBeInTheDocument();
    expect(screen.queryByText("case-11")).toBeNull();
    expect(screen.getByText("1–10 of 25 failed tests")).toBeInTheDocument();
  });
});

describe("CiActivityView", () => {
  const host = (queue: number): CiHostActivity => ({
    id: "h1",
    name: "Jenkins",
    kind: "jenkins",
    queue: many(queue, (i) => ({ since: null, why: `waiting-${i}`, app: null })),
    executors: many(12, (i) => ({ node: `node-${i}`, busy: false, number: null, app: null })),
    error: null,
  });

  it("pages the queue and the executors on their own keys", () => {
    search = "queue_h1_page=2";
    render(<CiActivityView hosts={[host(14)]} />);

    expect(screen.getByText("waiting-11")).toBeInTheDocument();
    expect(screen.queryByText("waiting-1")).toBeNull();
    expect(screen.getByText("node-10")).toBeInTheDocument();
    expect(screen.queryByText("node-11")).toBeNull();
  });

  it("shows no footer for a short queue", () => {
    render(<CiActivityView hosts={[host(3)]} />);

    expect(screen.queryByText(/of 3 jobs/)).toBeNull();
  });
});
