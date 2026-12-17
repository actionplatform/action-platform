import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentSettings } from "@/lib/api/agents";
import { AgentVisibilityPanel } from "./visibility-panel";

vi.mock("./actions", () => ({ saveAgentSettings: vi.fn() }));

const project = { id: "p1", name: "acme/storefront" };
const save = vi.fn();

function panel(initial: AgentSettings = { visibility: "project" }) {
  return render(<AgentVisibilityPanel project={project} initial={initial} save={save} />);
}

beforeEach(() => {
  save.mockReset().mockImplementation(async (_id: string, settings: AgentSettings) => ({ ok: true, data: settings }));
});

afterEach(cleanup);

describe("AgentVisibilityPanel", () => {
  it("shows the current choice and what it means", () => {
    panel({ visibility: "owner" });
    expect(screen.getByRole("region", { name: "Agent sessions" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Owner/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText(/Each person sees the sessions they opened/)).toBeInTheDocument();
  });

  it("saves a changed choice and updates the sentence at once", async () => {
    panel();
    fireEvent.click(screen.getByRole("radio", { name: /Maintainers/ }));
    expect(screen.getByRole("radio", { name: /Maintainers/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText(/Only maintainers, organization owners and admins/)).toBeInTheDocument();
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", { visibility: "maintainers" }));
  });

  it("rolls the choice back and says why when the save fails", async () => {
    save.mockResolvedValueOnce({ ok: false, error: "You may not change this project." });
    panel();
    fireEvent.click(screen.getByRole("radio", { name: /Owner/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You may not change this project.");
    expect(screen.getByRole("radio", { name: /Project/ })).toHaveAttribute("aria-checked", "true");
  });

  it("rolls the choice back when the call throws", async () => {
    save.mockRejectedValueOnce(new Error("boom"));
    panel();
    fireEvent.click(screen.getByRole("radio", { name: /Maintainers/ }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Project/ })).toHaveAttribute("aria-checked", "true");
  });

  it("moves between choices with the arrow keys and saves each one", async () => {
    panel();
    const first = screen.getByRole("radio", { name: /Project/ });
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(screen.getByRole("radio", { name: /Maintainers/ })).toHaveFocus();
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", { visibility: "maintainers" }));
  });
});
