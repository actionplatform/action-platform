import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BackMergeRow } from "@/lib/v1";
import { BackMergeBanner, backMergeLine, SyncDevelopButton } from "./back-merge";
import { BackMergeModeCard } from "./back-merge-mode-card";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const mocks = vi.hoisted(() => ({ previewSyncDevelop: vi.fn(), syncDevelop: vi.fn(), setBackMergeMode: vi.fn() }));
vi.mock("./actions", () => ({
  previewSyncDevelop: mocks.previewSyncDevelop,
  syncDevelop: mocks.syncDevelop,
  setBackMergeMode: mocks.setBackMergeMode,
}));

function row(over: Partial<BackMergeRow> = {}): BackMergeRow {
  return {
    id: "b1",
    status: "pending",
    mode: "auto",
    trigger: "merge #9",
    stable: "main",
    ref: "1.2.4",
    branch: "chore/sync-main-1.2.4",
    reason: "CI failed on m1abcdef0000",
    missing: [{ sha: "h1abcdef", subject: "fix(auth): expiry" }],
    pr_number: 20,
    pr_url: "https://github.com/acme/demo/pull/20",
    merge_sha: null,
    created_at: "2026-11-29T10:00:00Z",
    updated_at: "2026-11-29T10:05:00Z",
    ...over,
  };
}

const PREVIEW = { dry_run: true, stable: "main", develop: true, mode: "auto" as const, behind: [{ sha: "h1abcdef", subject: "fix(auth): expiry" }], branch: "chore/sync-main-m1abcde", open: null, job: null, poll: null };

describe("back-merge", () => {
  beforeEach(() => {
    mocks.previewSyncDevelop.mockReset();
    mocks.syncDevelop.mockReset();
    mocks.setBackMergeMode.mockReset();
    refresh.mockReset();
  });
  afterEach(cleanup);

  it("names a pending back-merge with its reason and pull request", () => {
    expect(backMergeLine(row())).toBe("back-merge pending: CI failed on m1abcdef0000 · PR #20");
    expect(backMergeLine(row({ status: "waiting", reason: null }))).toBe("back-merge waiting on CI · PR #20");
    expect(backMergeLine(row({ status: "merged" }))).toBeNull();
  });

  it("shows the banner only while it is open", () => {
    const { rerender } = render(<BackMergeBanner row={row()} />);
    expect(screen.getByRole("status")).toHaveTextContent("back-merge pending: CI failed on m1abcdef0000 · PR #20");
    expect(screen.getByRole("link")).toHaveAttribute("href", "https://github.com/acme/demo/pull/20");
    rerender(<BackMergeBanner row={row({ status: "merged" })} />);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("previews what develop lacks, then queues the sync", async () => {
    mocks.previewSyncDevelop.mockResolvedValue({ ok: true, data: PREVIEW });
    mocks.syncDevelop.mockResolvedValue({ ok: true, data: { ...PREVIEW, dry_run: false, job: "j1" } });
    render(<SyncDevelopButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: /Sync develop/ }));
    expect(await screen.findByText(/h1abcde fix\(auth\): expiry/)).toBeInTheDocument();
    expect(mocks.previewSyncDevelop).toHaveBeenCalledWith("p1", "a1");
    fireEvent.click(screen.getByRole("button", { name: "Open sync pull request" }));
    await waitFor(() => expect(mocks.syncDevelop).toHaveBeenCalledWith("p1", "a1"));
    expect(await screen.findByText(/Queued: the platform opens chore\/sync-main-m1abcde into develop/)).toBeInTheDocument();
    expect(refresh).toHaveBeenCalled();
  });

  it("does not offer a sync when develop lacks nothing", async () => {
    mocks.previewSyncDevelop.mockResolvedValue({ ok: true, data: { ...PREVIEW, behind: [] } });
    render(<SyncDevelopButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: /Sync develop/ }));
    expect(await screen.findByText(/no commit of/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open sync pull request" })).toBeDisabled();
  });

  it("does not open a second one while one is open", async () => {
    mocks.previewSyncDevelop.mockResolvedValue({ ok: true, data: { ...PREVIEW, open: row() } });
    render(<SyncDevelopButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: /Sync develop/ }));
    expect(await screen.findByText(/already open: PR #20/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open sync pull request" })).toBeDisabled();
  });

  it("switches the organization's mode", async () => {
    mocks.setBackMergeMode.mockResolvedValue({ ok: true, data: "manual" });
    render(<BackMergeModeCard initial="auto" canManage />);
    fireEvent.click(screen.getByRole("radio", { name: "Manual" }));
    await waitFor(() => expect(mocks.setBackMergeMode).toHaveBeenCalledWith("manual"));
    expect(await screen.findByText(/leaves the merge to you/)).toBeInTheDocument();
  });
});
