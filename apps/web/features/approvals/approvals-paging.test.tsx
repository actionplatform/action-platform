import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const replace = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/approvals",
  useSearchParams: () => new URLSearchParams("tab=history"),
}));

import { ApprovalsList } from "./approvals-list";
import { approvalRow } from "./fixtures";

const counts = { pending: 0, history: 25, to_decide: 0 };

describe("ApprovalsList paging", () => {
  afterEach(cleanup);

  it("shows the range and keeps the tab in the URL when the page changes", () => {
    const items = Array.from({ length: 10 }, (_, i) => approvalRow({ id: `r${i + 1}` }));
    render(<ApprovalsList tab="history" list={{ counts, items }} paging={{ total: 25, page: 1, per: 10 }} />);
    expect(screen.getByText("1–10 of 25 requests")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(replace).toHaveBeenCalledWith("/approvals?tab=history&page=2", { scroll: false });
  });

  it("has no footer without paging", () => {
    render(<ApprovalsList tab="history" list={{ counts, items: [approvalRow()] }} />);
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
  });
});
