import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PromptButton } from "./prompt-button";

afterEach(cleanup);

describe("PromptButton", () => {
  it("loads the brief only when opened and downloads it under its file name", async () => {
    const load = vi.fn(async () => ({ ok: true as const, data: "# Brief\n" }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    render(<PromptButton load={load} filename="deploy-fix-prompt.md" />);
    expect(load).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("# Brief");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: /Download \.md/ })); });
    expect(click).toHaveBeenCalled();
    expect(load).toHaveBeenCalledTimes(1);
  });
});
