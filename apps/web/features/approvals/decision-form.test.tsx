import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DecisionForm } from "./decision-form";
import { approvalRow } from "./fixtures";

const decideApproval = vi.fn();
vi.mock("./actions", () => ({ decideApproval: (...args: unknown[]) => decideApproval(...args) }));

describe("DecisionForm", () => {
  afterEach(() => { cleanup(); decideApproval.mockReset(); });

  it("approves with the note", async () => {
    decideApproval.mockResolvedValue({ ok: true, data: approvalRow({ status: "approved" }) });
    render(<DecisionForm approval={approvalRow()} />);
    fireEvent.change(screen.getByLabelText("Note (optional)"), { target: { value: "Ship it" } });
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(decideApproval).toHaveBeenCalledWith("r1", "approve", "Ship it"));
  });

  it("rejects", async () => {
    decideApproval.mockResolvedValue({ ok: true, data: approvalRow({ status: "rejected" }) });
    render(<DecisionForm approval={approvalRow()} />);
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(decideApproval).toHaveBeenCalledWith("r1", "reject", ""));
  });

  it("shows the refusal of a request that moved on", async () => {
    decideApproval.mockResolvedValue({ ok: false, error: "the request is cancelled: a new release was cut" });
    render(<DecisionForm approval={approvalRow()} />);
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("a new release was cut");
  });

  it("hides the buttons and says why when the caller cannot decide", () => {
    render(<DecisionForm approval={approvalRow({ can_decide: false, why_not: "you are not an approver of this request" })} />);
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Reject" })).toBeNull();
    expect(screen.getByText("You are not an approver of this request.")).toBeInTheDocument();
  });

  it("shows the outcome of a decided request instead of the buttons", () => {
    render(<DecisionForm approval={approvalRow({ status: "rejected", can_decide: false, why_not: "the request is rejected", decisions: [{ user_id: "u1", name: "Bruno", decision: "rejected", note: "Not on a Friday", via: "web", at: "2026-11-30T11:00:00Z" }] })} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("Rejected by Bruno. Nothing runs.")).toBeInTheDocument();
  });
});
