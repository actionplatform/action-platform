import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.fn();
const changePassword = vi.fn();
const signOut = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("@/features/account/actions", () => ({ changePassword: (...args: unknown[]) => changePassword(...args) }));
vi.mock("@/lib/auth-actions", () => ({ signOut: (...args: unknown[]) => signOut(...args) }));

import { ChangePasswordForm } from "./change-password-form";

function fill(next = "bobs-own-password", confirm = next) {
  fireEvent.change(screen.getByLabelText("Current password"), { target: { value: "chosen-by-ana" } });
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: next } });
  fireEvent.change(screen.getByLabelText("Repeat the new password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
}

describe("ChangePasswordForm", () => {
  beforeEach(() => {
    push.mockReset();
    changePassword.mockReset();
    signOut.mockReset();
  });
  afterEach(cleanup);

  it("changes the password and goes on to the projects", async () => {
    changePassword.mockResolvedValue({ ok: true, data: null });
    render(<ChangePasswordForm email="bob@example.com" />);
    fill();
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects"));
    expect(changePassword).toHaveBeenCalledWith("chosen-by-ana", "bobs-own-password");
  });

  it("stays on the page and shows what the API refused", async () => {
    changePassword.mockResolvedValue({ ok: false, error: "the current password is wrong" });
    render(<ChangePasswordForm email="bob@example.com" />);
    fill();
    expect(await screen.findByRole("alert")).toHaveTextContent("the current password is wrong");
    expect(push).not.toHaveBeenCalled();
  });

  it("refuses new passwords that do not match", () => {
    render(<ChangePasswordForm email="bob@example.com" />);
    fill("bobs-own-password", "something-else");
    expect(screen.getByRole("alert")).toHaveTextContent("the new passwords do not match");
    expect(changePassword).not.toHaveBeenCalled();
  });

  it("signs out", async () => {
    signOut.mockResolvedValue({ ok: true, data: null });
    render(<ChangePasswordForm email="bob@example.com" />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/login"));
  });
});
