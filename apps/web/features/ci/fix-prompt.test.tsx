import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CiRunStatus, PipelineRunDetail } from "@/lib/ci-kinds";
import { RunView } from "./run-view";

const mocks = vi.hoisted(() => ({ ciFixPrompt: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1/apps/a1/pipelines/7",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({
  ciFixPrompt: mocks.ciFixPrompt,
  readCiLog: vi.fn(async () => ({ ok: true, data: { text: "", nextStart: 0, more: false, truncated: false, start: 0, size: 0 } })),
  readCiTests: vi.fn(async () => ({ ok: true, data: null })),
  readCiArtifacts: vi.fn(async () => ({ ok: true, data: [] })),
}));

const MARKDOWN = "# Fix the failed CI run #7 of demo\n\n## Goal\n";
const write = vi.fn(async () => undefined);

function detail(status: CiRunStatus): PipelineRunDetail {
  return {
    run: { job: "team/demo/main", number: 7, status, name: null, url: null, branch: "main", sha: "abc1234", trigger: null, startedAt: null, durationMs: null },
    job: { name: "team/demo/main", kind: "ci", label: "CI" },
    parameters: {},
    causes: [],
    changes: [],
    stages: null,
    pendingInputs: null,
    waiting: null,
    supports: { log: false, tests: false, artifacts: false },
  };
}

function view(status: CiRunStatus) {
  return render(<RunView projectId="p1" appId="a1" base="/projects/p1/apps/a1/pipelines" repositoryUrl={null} detail={detail(status)} tab="details" />);
}

describe("failed run prompt", () => {
  beforeEach(() => {
    mocks.ciFixPrompt.mockReset();
    mocks.ciFixPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("previews and copies the brief of a failed run", async () => {
    view("failure");
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    const preview = await screen.findByLabelText("Prompt preview");
    expect(preview).toHaveTextContent("## Goal");
    expect(mocks.ciFixPrompt).toHaveBeenCalledWith("p1", "a1", "team/demo/main", 7);
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Fix prompt copied"));
  });

  it("is offered on an unstable run too", () => {
    view("unstable");
    expect(screen.getByRole("button", { name: "Copy prompt" })).toBeInTheDocument();
  });

  it("is not offered on a run that did not fail", () => {
    view("success");
    expect(screen.queryByRole("button", { name: "Copy prompt" })).toBeNull();
  });

  it("shows the error when the platform refuses", async () => {
    mocks.ciFixPrompt.mockResolvedValue({ ok: false, error: "run 7 is success: the brief is for a failed run" });
    view("failure");
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("the brief is for a failed run");
  });
});
