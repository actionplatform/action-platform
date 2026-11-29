import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProjectContextButton } from "./context-prompt";

const mocks = vi.hoisted(() => ({ contextPrompt: vi.fn() }));
vi.mock("./actions", () => ({ contextPrompt: mocks.contextPrompt }));

const MARKDOWN = "# Project Web: context\n\n## Goal\n";
const write = vi.fn(async () => undefined);

describe("project context prompt", () => {
  beforeEach(() => {
    mocks.contextPrompt.mockReset();
    mocks.contextPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("previews the project's brief", async () => {
    render(<ProjectContextButton projectId="p1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("## Goal");
    expect(mocks.contextPrompt).toHaveBeenCalledWith("p1");
  });

  it("copies the markdown and tells it", async () => {
    render(<ProjectContextButton projectId="p1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await screen.findByLabelText("Prompt preview");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Project prompt copied"));
  });

  it("shows the error when the platform refuses", async () => {
    mocks.contextPrompt.mockResolvedValue({ ok: false, error: "project not found" });
    render(<ProjectContextButton projectId="p1" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByText("project not found")).toBeInTheDocument();
  });
});
