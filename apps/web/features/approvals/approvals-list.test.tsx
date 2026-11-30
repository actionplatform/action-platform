import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ApprovalsList, ApprovalsTabs } from "./approvals-list";
import { approvalRow } from "./fixtures";

const counts = { pending: 2, history: 5, to_decide: 1 };

describe("Approvals list", () => {
  afterEach(cleanup);

  it("shows each tab with its count", () => {
    render(<ApprovalsTabs tab="pending" counts={counts} />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => [t.textContent, t.getAttribute("aria-selected"), t.getAttribute("href")])).toEqual([
      ["Pending2", "true", "?tab=pending"],
      ["History5", "false", "?tab=history"],
    ]);
  });

  it("links each request to its page and marks the ones waiting for the caller", () => {
    const now = Date.parse("2026-11-30T10:12:00Z");
    render(<ApprovalsList tab="pending" now={now} list={{ counts, items: [approvalRow(), approvalRow({ id: "r2", title: "web 1.0.0 → prod", can_decide: false, agent: true, requested_via: "Claude Code" })] }} />);
    const rows = screen.getAllByRole("link");
    expect(rows.map((r) => r.getAttribute("href"))).toEqual(["/approvals/r1", "/approvals/r2"]);
    expect(within(rows[0]).getByText("Your turn")).toBeInTheDocument();
    expect(within(rows[0]).getByText("12 min ago")).toBeInTheDocument();
    expect(within(rows[1]).queryByText("Your turn")).toBeNull();
    expect(within(rows[1]).getByText("Ana through Claude Code")).toBeInTheDocument();
  });

  it("says so when nothing waits", () => {
    render(<ApprovalsList tab="pending" list={{ counts: { pending: 0, history: 0, to_decide: 0 }, items: [] }} />);
    expect(screen.getByText("Nothing waiting for a decision.")).toBeInTheDocument();
  });
});
