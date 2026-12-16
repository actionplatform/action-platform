import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LiveSettingsRow } from "@/lib/v1";
import { ProjectVisibilityCard } from "./project-visibility-card";

vi.mock("./actions", () => ({ saveLiveSettings: vi.fn() }));

const project = { id: "p1", name: "acme/storefront" };
const save = vi.fn();

function card(initial: LiveSettingsRow) {
  return render(<ProjectVisibilityCard project={project} initial={initial} save={save} />);
}

const sharing = (over: Partial<LiveSettingsRow> = {}): LiveSettingsRow => ({ enabled: true, audience: "team", detail: "logs", ...over });
const toggle = () => screen.getByRole("switch", { name: "Share acme/storefront on the web" });

beforeEach(() => {
  save.mockReset().mockImplementation(async (_id: string, settings: LiveSettingsRow) => ({ ok: true, data: settings }));
});

afterEach(cleanup);

describe("ProjectVisibilityCard", () => {
  it("shows how the project is shared and the sentence for it", () => {
    card(sharing());
    expect(screen.getByText("Sharing activity on the web")).toBeInTheDocument();
    expect(toggle()).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: /My team/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: /Full logs/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Seen by members of the team that owns the project, plus organization owners and admins. They get status and log lines.")).toBeInTheDocument();
  });

  it("dims and disables the choices while sharing is off", () => {
    card(sharing({ enabled: false }));
    expect(screen.getByText("Off. Activity stays on the machine")).toBeInTheDocument();
    expect(screen.getByText("Nobody sees this project on the web.")).toBeInTheDocument();
    for (const radio of screen.getAllByRole("radio")) expect(radio).toBeDisabled();
  });

  it("turns sharing on without asking and saves the whole setting", async () => {
    card(sharing({ enabled: false }));
    fireEvent.click(toggle());
    expect(toggle()).toHaveAttribute("aria-checked", "true");
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", sharing()));
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("updates the sentence at once and saves a changed audience", async () => {
    let finish: (value: unknown) => void = () => {};
    save.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    card(sharing());
    fireEvent.click(screen.getByRole("radio", { name: /Organization/ }));
    expect(screen.getByRole("radio", { name: /Organization/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText(/Seen by every member of the organization/)).toBeInTheDocument();
    expect(save).toHaveBeenCalledWith("p1", sharing({ audience: "org" }));
    await act(async () => finish({ ok: true, data: sharing({ audience: "org" }) }));
    expect(screen.getByRole("radio", { name: /Organization/ })).toHaveAttribute("aria-checked", "true");
  });

  it("rolls the choice back and says why when the save fails", async () => {
    save.mockResolvedValueOnce({ ok: false, error: "You may not change this project." });
    card(sharing());
    fireEvent.click(screen.getByRole("radio", { name: /Status only/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You may not change this project.");
    expect(screen.getByRole("radio", { name: /Full logs/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText(/They get status and log lines\./)).toBeInTheDocument();
  });

  it("rolls the switch back when the call throws", async () => {
    save.mockRejectedValueOnce(new Error("boom"));
    card(sharing({ enabled: false }));
    fireEvent.click(toggle());
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(toggle()).toHaveAttribute("aria-checked", "false");
  });

  it("asks before turning sharing off and does nothing on cancel", () => {
    card(sharing());
    fireEvent.click(toggle());
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Stop sharing acme/storefront?")).toBeInTheDocument();
    expect(within(dialog).getByText("It hides existing activity for everyone who could see it.")).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(save).not.toHaveBeenCalled();
    expect(toggle()).toHaveAttribute("aria-checked", "true");
  });

  it("turns sharing off once confirmed", async () => {
    card(sharing());
    fireEvent.click(toggle());
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Stop sharing" }));
    expect(toggle()).toHaveAttribute("aria-checked", "false");
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", sharing({ enabled: false })));
  });

  it("moves between audiences with the arrow keys and saves each one", async () => {
    card(sharing({ audience: "me" }));
    const first = screen.getByRole("radio", { name: /Only me/ });
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(screen.getByRole("radio", { name: /My team/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: /My team/ })).toHaveFocus();
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", sharing({ audience: "team" })));
  });
});
