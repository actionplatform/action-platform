import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MoveAppsDialog } from "./move-apps-dialog";

const mocks = vi.hoisted(() => ({ moveApps: vi.fn() }));
vi.mock("../actions", () => ({ moveApps: mocks.moveApps }));

const apps = [{ id: "a1", name: "docs" }, { id: "a2", name: "site" }, { id: "a3", name: "ci" }];
const targets = [{ id: "p2", name: "Site", slug: "site" }];

function setup(onMoved = vi.fn()) {
  render(<MoveAppsDialog open onClose={vi.fn()} onMoved={onMoved} projectName="Core" apps={apps} targets={targets} />);
  fireEvent.click(screen.getByLabelText("docs"));
  fireEvent.click(screen.getByLabelText("ci"));
  fireEvent.click(screen.getByRole("combobox", { name: "Target project" }));
  fireEvent.click(screen.getByRole("option", { name: /Site/ }));
  return onMoved;
}

describe("MoveAppsDialog", () => {
  beforeEach(() => mocks.moveApps.mockReset());
  afterEach(cleanup);

  it("moves the selected apps in one call", async () => {
    mocks.moveApps.mockResolvedValue({ ok: true, data: { apps: [] } });
    const onMoved = setup();
    fireEvent.click(screen.getByRole("button", { name: "Move 2 apps" }));
    await waitFor(() => expect(onMoved).toHaveBeenCalled());
    expect(mocks.moveApps).toHaveBeenCalledWith(["a1", "a3"], "p2");
  });

  it("shows the refusal and moves nothing on screen", async () => {
    mocks.moveApps.mockResolvedValue({ ok: false, error: "needs project.manage on the source" });
    const onMoved = setup();
    fireEvent.click(screen.getByRole("button", { name: "Move 2 apps" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("needs project.manage on the source");
    expect(onMoved).not.toHaveBeenCalled();
  });

  it("stays disabled until an app and a project are picked", () => {
    render(<MoveAppsDialog open onClose={vi.fn()} onMoved={vi.fn()} projectName="Core" apps={apps} targets={targets} />);
    expect(screen.getByRole("button", { name: "Move app" })).toBeDisabled();
  });
});
