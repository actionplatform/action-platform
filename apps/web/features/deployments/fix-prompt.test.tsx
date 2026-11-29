import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { JobRow } from "@/lib/v1";

const mocks = vi.hoisted(() => ({ deployFixPrompt: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }) }));
vi.mock("@/features/jobs", () => ({ LiveLog: ({ title }: { title: string }) => <div>{title}</div> }));
vi.mock("./actions", () => ({ startDeploy: vi.fn(), deployFixPrompt: mocks.deployFixPrompt }));

import { DeploymentView } from "./deployment-view";

const MARKDOWN = "# Fix the failed deploy of demo v1.2.0 to prod\n\n## Goal\n";
const write = vi.fn(async () => undefined);

const job = (extra: Partial<JobRow> = {}): JobRow => ({
  id: "job-12345678",
  kind: "deploy",
  status: "failed",
  attempts: 1,
  no_worker: false,
  stage: "prod",
  version: "1.2.0",
  error: "AccessDenied",
  created_at: "2026-11-28T10:00:00Z",
  updated_at: "2026-11-28T10:05:00Z",
  finished_at: "2026-11-28T10:05:00Z",
  ...extra,
});

function view(failed: { id: string; target: string }[], extra: Partial<JobRow> = {}) {
  return render(<DeploymentView job={job(extra)} base="/projects/p1/apps/a1" projectId="p1" appId="a1" registryId="r1" canDeploy={false} failed={failed} />);
}

describe("deploy fix prompt", () => {
  beforeEach(() => {
    mocks.deployFixPrompt.mockReset();
    mocks.deployFixPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("previews and copies the brief of the failed deployment", async () => {
    view([{ id: "d1", target: "lambda" }]);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    const preview = await screen.findByLabelText("Prompt preview");
    expect(preview).toHaveTextContent("## Goal");
    expect(mocks.deployFixPrompt).toHaveBeenCalledWith("p1", "a1", "d1");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Prompt copied"));
  });

  it("names the target when several of the run failed", () => {
    view([{ id: "d1", target: "lambda" }, { id: "d2", target: "ghcr" }]);
    expect(screen.getByRole("button", { name: "Copy prompt: lambda" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy prompt: ghcr" })).toBeInTheDocument();
  });

  it("shows the refusal of the platform", async () => {
    mocks.deployFixPrompt.mockResolvedValue({ ok: false, error: "deployment not found" });
    view([{ id: "d1", target: "lambda" }]);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("deployment not found");
  });

  it("is not offered when nothing failed", () => {
    view([], { status: "done", error: null });
    expect(screen.queryByRole("button", { name: /Copy prompt/ })).toBeNull();
  });
});
