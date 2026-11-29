import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AiTaskOutcomeRow } from "@/lib/v1";
import { AiSuggestion } from "./ai-suggestion";

const startAiTask = vi.fn();
const readAiTask = vi.fn();
vi.mock("./actions", () => ({
  startAiTask: (...args: unknown[]) => startAiTask(...args),
  readAiTask: (...args: unknown[]) => readAiTask(...args),
}));

const jobLog = { lines: [{ seq: 0, line: "readme_summary on web with xai/grok-4.7" }], finished: false, status: "running", noWorker: null as string | null };
vi.mock("@/features/jobs", () => ({ useJobLog: (id: string | null) => (id ? { ...jobLog } : { lines: [], finished: true, status: "unknown", noWorker: null }) }));

function outcome(over: Partial<AiTaskOutcomeRow> = {}): AiTaskOutcomeRow {
  return {
    task: "readme_summary",
    value: { text: "the web app" },
    dropped: [{ field: "apps[0].ci", reason: "unknown CI runner: travis" }],
    evidence: ["README.md"],
    usage: { input_tokens: 100, output_tokens: 50 },
    provider: "xai",
    model: "grok-4.7",
    prompt_version: "v1",
    digest: "abc",
    attempts: 1,
    skipped: [".env"],
    notices: [".env was not sent: it may hold secrets"],
    reused: false,
    result_id: "r1",
    ...over,
  };
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  jobLog.finished = false;
});

describe("AiSuggestion", () => {
  it("renders nothing while AI is off", () => {
    const { container } = render(<AiSuggestion projectId="p" appId="a" task="readme_summary" available={false} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("starts the task, shows progress, then the proposal with what was dropped", async () => {
    startAiTask.mockResolvedValue({ ok: true, data: { job_id: "j1", task: "readme_summary" } });
    readAiTask.mockResolvedValue({ ok: true, data: { job_id: "j1", task: "readme_summary", status: "done", error: null, result: outcome() } });
    const onResult = vi.fn();
    const view = render(<AiSuggestion projectId="p" appId="a" task="readme_summary" available onResult={onResult}>{(r) => <p>{String(r.value.text)}</p>}</AiSuggestion>);
    fireEvent.click(screen.getByRole("button", { name: "Suggest with AI" }));

    await waitFor(() => expect(startAiTask).toHaveBeenCalledWith("p", "a", "readme_summary", {}));
    expect(await screen.findByText(/readme_summary on web/)).toBeInTheDocument();

    jobLog.finished = true;
    jobLog.status = "done";
    await act(async () => view.rerender(<AiSuggestion projectId="p" appId="a" task="readme_summary" available onResult={onResult}>{(r) => <p>{String(r.value.text)}</p>}</AiSuggestion>));

    expect(await screen.findByText("the web app")).toBeInTheDocument();
    expect(screen.getByText(/xai\/grok-4.7/)).toBeInTheDocument();
    expect(screen.getByText(/unknown CI runner: travis/)).toBeInTheDocument();
    expect(screen.getByText(/.env was not sent/)).toBeInTheDocument();
    expect(onResult).toHaveBeenCalledTimes(1);
  });

  it("shows why it could not start", async () => {
    startAiTask.mockResolvedValue({ ok: false, error: "AI is off for this organization" });
    render(<AiSuggestion projectId="p" appId="a" task="readme_summary" available />);
    fireEvent.click(screen.getByRole("button", { name: "Suggest with AI" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("AI is off");
  });
});
