import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppContextButton } from "./app-context-prompt";

const mocks = vi.hoisted(() => ({ appContextPrompt: vi.fn() }));
vi.mock("./actions", () => ({ appContextPrompt: mocks.appContextPrompt }));

const MARKDOWN = "# Work on demo\n\n## Goal\n";
const write = vi.fn(async () => undefined);

describe("app context prompt", () => {
  beforeEach(() => {
    mocks.appContextPrompt.mockReset();
    mocks.appContextPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("previews the brief of the app", async () => {
    render(<AppContextButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("## Goal");
    expect(mocks.appContextPrompt).toHaveBeenCalledWith("p1", "a1");
    expect(screen.getByRole("button", { name: /Download \.md/ })).toBeEnabled();
  });

  it("copies the markdown and tells it", async () => {
    render(<AppContextButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await screen.findByLabelText("Prompt preview");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("App context prompt copied"));
  });

  it("shows the error when the platform refuses", async () => {
    mocks.appContextPrompt.mockResolvedValue({ ok: false, error: "app not found" });
    render(<AppContextButton projectId="p1" appId="a1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("app not found");
    expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })).toBeDisabled();
  });
});
