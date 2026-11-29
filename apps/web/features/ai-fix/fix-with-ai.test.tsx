import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FixWithAiButton } from "./fix-with-ai";

const mocks = vi.hoisted(() => ({ startAiFix: vi.fn(), aiFixRun: vi.fn(), cancelAiFix: vi.fn() }));
vi.mock("./actions", () => mocks);
vi.mock("@/features/jobs", () => ({ LiveLog: ({ jobId }: { jobId: string }) => <pre aria-label="Agent log">{jobId}</pre> }));

const PR = { number: 90, url: "https://github.com/acme/demo/pull/90" };

function run(over: Record<string, unknown> = {}) {
  return { job_id: "j1", app_id: "a1", kind: "security_fix_ai", status: "running", cancel_requested: false, steps: 0, usage: { input_tokens: 0, output_tokens: 0 }, created_at: "2026-11-29T06:00:00Z", ...over };
}

const dialog = () => screen.getByRole("dialog");

describe("Fix with AI", () => {
  beforeEach(() => {
    mocks.startAiFix.mockReset();
    mocks.aiFixRun.mockReset();
    mocks.cancelAiFix.mockReset();
  });
  afterEach(cleanup);

  it("starts the run, follows the agent's log and links the pull request", async () => {
    mocks.startAiFix.mockResolvedValue({ ok: true, data: "j1" });
    mocks.aiFixRun.mockResolvedValueOnce({ ok: true, data: run() });
    mocks.aiFixRun.mockResolvedValue({ ok: true, data: run({ status: "pr_opened", pull_request: PR, summary: "add() subtracted." }) });
    render(<FixWithAiButton projectId="p1" appId="a1" kind="security_fix_ai" />);

    fireEvent.click(screen.getByRole("button", { name: /Fix with AI/ }));

    await waitFor(() => expect(within(dialog()).getByRole("link", { name: /Review PR #90/ })).toHaveAttribute("href", PR.url), { timeout: 5000 });
    expect(mocks.startAiFix).toHaveBeenCalledWith("p1", "a1", "security_fix_ai", undefined, undefined);
    expect(within(dialog()).getByLabelText("Agent log")).toHaveTextContent("j1");
    expect(dialog()).toHaveTextContent("add() subtracted.");
    expect(within(dialog()).getByRole("link", { name: "Transcript" })).toHaveAttribute("href", "/projects/p1/apps/a1/ai-fix/j1");
  });

  it("says why no pull request was opened and shows the test output", async () => {
    mocks.startAiFix.mockResolvedValue({ ok: true, data: "j1" });
    mocks.aiFixRun.mockResolvedValue({ ok: true, data: run({ status: "no_pr", reason: "no pull request: the app's tests fail on the agent's changes", tests: "FAILED test_add" }) });
    render(<FixWithAiButton projectId="p1" appId="a1" kind="ci_fix_ai" run={12} job="ci" />);

    fireEvent.click(screen.getByRole("button", { name: /Fix with AI/ }));

    await waitFor(() => expect(within(dialog()).getByRole("alert")).toHaveTextContent("tests fail"));
    expect(dialog()).toHaveTextContent("FAILED test_add");
    expect(mocks.startAiFix).toHaveBeenCalledWith("p1", "a1", "ci_fix_ai", 12, "ci");
    expect(within(dialog()).queryByRole("link", { name: /Review PR/ })).toBeNull();
  });

  it("stops a running agent", async () => {
    mocks.startAiFix.mockResolvedValue({ ok: true, data: "j1" });
    mocks.aiFixRun.mockResolvedValue({ ok: true, data: run() });
    mocks.cancelAiFix.mockResolvedValue({ ok: true, data: run({ cancel_requested: true }) });
    render(<FixWithAiButton projectId="p1" appId="a1" kind="security_fix_ai" />);

    fireEvent.click(screen.getByRole("button", { name: /Fix with AI/ }));
    fireEvent.click(await within(dialog()).findByRole("button", { name: /Stop/ }));

    await waitFor(() => expect(dialog()).toHaveTextContent("Stopping before the model's next turn"));
    expect(mocks.cancelAiFix).toHaveBeenCalledWith("p1", "a1", "j1");
  });

  it("shows the refusal when AI is off", async () => {
    mocks.startAiFix.mockResolvedValue({ ok: false, error: "the organization has not enabled AI" });
    render(<FixWithAiButton projectId="p1" appId="a1" kind="security_fix_ai" />);

    fireEvent.click(screen.getByRole("button", { name: /Fix with AI/ }));

    await waitFor(() => expect(within(dialog()).getByRole("alert")).toHaveTextContent("has not enabled AI"));
    expect(mocks.aiFixRun).not.toHaveBeenCalled();
  });
});
