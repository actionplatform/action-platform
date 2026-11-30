import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.fn();
const signIn = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("@/lib/auth-actions", () => ({ signIn: (...args: unknown[]) => signIn(...args) }));
vi.mock("@/components/google-button", () => ({ GoogleButton: () => null }));

import { LoginForm } from "./login-form";

function submit() {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "bob@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "chosen-by-ana" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("LoginForm", () => {
  beforeEach(() => {
    push.mockReset();
    signIn.mockReset();
  });
  afterEach(cleanup);

  it("sends a user who has to change the password to the change-password page", async () => {
    signIn.mockResolvedValue({ ok: true, data: { mustChangePassword: true } });
    render(<LoginForm next="/projects/p1" />);
    submit();
    await waitFor(() => expect(push).toHaveBeenCalledWith("/change-password"));
  });

  it("sends everyone else where they were going", async () => {
    signIn.mockResolvedValue({ ok: true, data: { mustChangePassword: false } });
    render(<LoginForm next="/projects/p1" />);
    submit();
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects/p1"));
  });
});
