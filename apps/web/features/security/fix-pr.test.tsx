import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { APPS, finding, report } from "./fixtures";
import { SecurityView } from "./security-view";

const mocks = vi.hoisted(() => ({ openFixPr: vi.fn(), fixJob: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: mocks.refresh }),
  usePathname: () => "/projects/p1/security",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({
  scanProject: vi.fn(async () => ({ ok: true, data: null })),
  acceptRisk: vi.fn(async () => ({ ok: true, data: null })),
  fixPrompt: vi.fn(async () => ({ ok: true, data: "" })),
  openFixPr: mocks.openFixPr,
  fixJob: mocks.fixJob,
}));
vi.mock("@/features/jobs", () => ({ LiveLog: ({ jobId }: { jobId: string }) => <pre aria-label="Fix job log">{jobId}</pre> }));

const PR = { number: 88, url: "https://gitlab.com/o/r/-/merge_requests/88" };

function view(props: Partial<Parameters<typeof SecurityView>[0]> = {}) {
  return render(<SecurityView projectId="p1" report={report()} apps={APPS} weeks={[]} accepted={[]} filter="all" canScan={false} canAccept={false} canOpenPr {...props} />);
}

const dialog = () => screen.getByRole("dialog");

describe("open fix PR", () => {
  beforeEach(() => {
    mocks.openFixPr.mockReset();
    mocks.fixJob.mockReset();
    mocks.refresh.mockReset();
  });
  afterEach(cleanup);

  it("queues the job, follows it and links the pull request", async () => {
    mocks.openFixPr.mockResolvedValue({ ok: true, data: { job_id: "j1", pull_request: null } });
    mocks.fixJob.mockResolvedValueOnce({ ok: true, data: { status: "running", error: null, pull_request: null, skipped: null, left: [] } });
    mocks.fixJob.mockResolvedValue({ ok: true, data: { status: "done", error: null, pull_request: PR, skipped: null, left: [{ package: "jinja2", lockfile: "uv.lock", reason: "uv kept a version below 3.1.6" }] } });
    view();

    fireEvent.click(screen.getByRole("button", { name: /Open fix PR/ }));

    await waitFor(() => expect(within(dialog()).getByRole("link", { name: /Review PR #88/ })).toHaveAttribute("href", PR.url), { timeout: 5000 });
    expect(mocks.openFixPr).toHaveBeenCalledWith("p1", "a1");
    expect(within(dialog()).getByLabelText("Fix job log")).toHaveTextContent("j1");
    expect(dialog()).toHaveTextContent("uv kept a version below 3.1.6");
    expect(mocks.refresh).toHaveBeenCalled();
  });

  it("links an open fix pull request without a job", async () => {
    mocks.openFixPr.mockResolvedValue({ ok: true, data: { job_id: null, pull_request: PR } });
    view();

    fireEvent.click(screen.getByRole("button", { name: /Open fix PR/ }));

    await waitFor(() => expect(dialog()).toHaveTextContent("already open for this app: #88"));
    expect(mocks.fixJob).not.toHaveBeenCalled();
  });

  it("says why the job failed", async () => {
    mocks.openFixPr.mockResolvedValue({ ok: true, data: { job_id: "j2", pull_request: null } });
    mocks.fixJob.mockResolvedValue({ ok: true, data: { status: "failed", error: "push refused", pull_request: null, skipped: null, left: [] } });
    view();

    fireEvent.click(screen.getByRole("button", { name: /Open fix PR/ }));

    await waitFor(() => expect(within(dialog()).getByRole("alert")).toHaveTextContent("push refused"));
  });

  it("is not offered without a fix or when a PR is already linked", () => {
    view({ report: report({ items: [finding({ fixed_in: null })] }) });
    expect(screen.queryByRole("button", { name: /Open fix PR/ })).not.toBeInTheDocument();
    cleanup();
    view({ report: report({ items: [finding({ apps: [{ ...finding().apps[0], fix_pr: PR }] })] }) });
    expect(screen.queryByRole("button", { name: /Open fix PR/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Review PR #88/ })).toBeInTheDocument();
  });
});
