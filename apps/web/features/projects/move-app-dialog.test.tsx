import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MoveAppDialog } from "./move-app-dialog";

const mocks = vi.hoisted(() => ({ moveApp: vi.fn() }));
vi.mock("./actions", () => ({ moveApp: mocks.moveApp }));

const targets = [{ id: "p2", name: "Site", slug: "site" }];

function open(onMoved = vi.fn()) {
  render(<MoveAppDialog open onClose={vi.fn()} onMoved={onMoved} appId="a1" name="docs" targets={targets} />);
  fireEvent.click(screen.getByRole("combobox", { name: "Target project" }));
  fireEvent.click(screen.getByRole("option", { name: /Site/ }));
  return onMoved;
}

describe("MoveAppDialog", () => {
  beforeEach(() => mocks.moveApp.mockReset());
  afterEach(cleanup);

  it("moves the app to the chosen project", async () => {
    mocks.moveApp.mockResolvedValue({ ok: true, data: { project: { id: "p2" } } });
    const onMoved = open();
    fireEvent.click(screen.getByRole("button", { name: "Move app" }));
    await waitFor(() => expect(onMoved).toHaveBeenCalledWith("p2"));
    expect(mocks.moveApp).toHaveBeenCalledWith("a1", "p2");
  });

  it("shows the detail the platform refused with", async () => {
    mocks.moveApp.mockResolvedValue({ ok: false, error: "target project is in another organization" });
    const onMoved = open();
    fireEvent.click(screen.getByRole("button", { name: "Move app" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("target project is in another organization");
    expect(onMoved).not.toHaveBeenCalled();
  });

  it("needs a target before it moves", () => {
    render(<MoveAppDialog open onClose={vi.fn()} onMoved={vi.fn()} appId="a1" name="docs" targets={targets} />);
    expect(screen.getByRole("button", { name: "Move app" })).toBeDisabled();
  });
});
