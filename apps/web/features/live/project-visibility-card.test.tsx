import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LiveSettingsRow } from "@/lib/v1";
import { AUDIENCES, DETAILS, summarySentence } from "./model";
import { ProjectVisibilityCard } from "./project-visibility-card";

vi.mock("./actions", () => ({ saveLiveSettings: vi.fn() }));

const project = { id: "p1", name: "acme/storefront" };
const save = vi.fn();

function card(initial: LiveSettingsRow, teamName: string | null = "Platform") {
  return render(<ProjectVisibilityCard project={project} initial={initial} teamName={teamName} save={save} />);
}

const sharing = (over: Partial<LiveSettingsRow> = {}): LiveSettingsRow => ({ enabled: true, audience: "team", detail: "logs", ...over });
const toggle = () => screen.getByRole("switch", { name: "Share acme/storefront on the web" });

beforeEach(() => {
  save.mockReset().mockImplementation(async (_id: string, settings: LiveSettingsRow) => ({ ok: true, data: settings }));
});

afterEach(cleanup);

describe("ProjectVisibilityCard", () => {
  it("shows the groups, the current choice and the sentence for it", () => {
    card(sharing());
    expect(screen.getByRole("group", { name: "Visible to" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Detail level" })).toBeInTheDocument();
    expect(toggle()).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: /My team/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /Full logs/ })).toBeChecked();
    expect(screen.getByText("Members of Platform")).toBeInTheDocument();
    expect(screen.getByText(summarySentence(sharing(), "Platform"))).toBeInTheDocument();
  });

  it.each(AUDIENCES.flatMap((a) => DETAILS.map((d) => ({ audience: a.id, detail: d.id }))))("describes $audience with $detail", ({ audience, detail }) => {
    card(sharing({ audience, detail }));
    expect(screen.getByText(summarySentence({ enabled: true, audience, detail }, "Platform"))).toBeInTheDocument();
  });

  it("says no team is assigned when the project has none", () => {
    card(sharing(), null);
    expect(screen.getByText("No team assigned")).toBeInTheDocument();
    expect(screen.getByText(/No team owns this project/)).toBeInTheDocument();
  });

  it("disables the choices and says so while sharing is off", () => {
    card(sharing({ enabled: false }));
    expect(screen.getByText("Live sharing is disabled for this project.")).toBeInTheDocument();
    for (const radio of screen.getAllByRole("radio")) expect(radio).toBeDisabled();
  });

  it("turns sharing on without asking and saves the whole setting", async () => {
    card(sharing({ enabled: false }));
    fireEvent.click(toggle());
    expect(toggle()).toHaveAttribute("aria-checked", "true");
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", sharing()));
    expect(await screen.findByText("Saved")).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("updates the sentence at once, shows Saving and saves a changed audience", async () => {
    let finish: (value: unknown) => void = () => {};
    save.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    card(sharing());
    fireEvent.click(screen.getByRole("radio", { name: /Organization/ }));
    expect(screen.getByRole("radio", { name: /Organization/ })).toBeChecked();
    expect(screen.getByText(/Every organization member can see/)).toBeInTheDocument();
    expect(screen.getByText("Saving…")).toBeInTheDocument();
    await waitFor(() => expect(save).toHaveBeenCalledWith("p1", sharing({ audience: "org" })));
    await act(async () => finish({ ok: true, data: sharing({ audience: "org" }) }));
    expect(screen.getByRole("radio", { name: /Organization/ })).toBeChecked();
    expect(screen.getByText("Saved")).toBeInTheDocument();
  });

  it("saves quick changes one after the other", async () => {
    card(sharing());
    fireEvent.click(screen.getByRole("radio", { name: /Organization/ }));
    fireEvent.click(screen.getByRole("radio", { name: /Status only/ }));
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save).toHaveBeenNthCalledWith(1, "p1", sharing({ audience: "org" }));
    expect(save).toHaveBeenNthCalledWith(2, "p1", sharing({ audience: "org", detail: "status" }));
  });

  it("rolls the choice back and says why when the save fails", async () => {
    save.mockResolvedValueOnce({ ok: false, error: "You may not change this project." });
    card(sharing());
    fireEvent.click(screen.getByRole("radio", { name: /Status only/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You may not change this project.");
    expect(screen.getByRole("radio", { name: /Full logs/ })).toBeChecked();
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
});
