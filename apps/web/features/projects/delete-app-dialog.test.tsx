import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DeleteAppDialog } from "./delete-app-dialog";

const mocks = vi.hoisted(() => ({ appRemoval: vi.fn(), removeApp: vi.fn() }));
vi.mock("./actions", () => ({ appRemoval: mocks.appRemoval, removeApp: mocks.removeApp }));

function show() {
  render(<DeleteAppDialog open onClose={vi.fn()} onDeleted={vi.fn()} projectId="p1" appId="a1" name="docs" repositoryUrl={null} />);
}

describe("DeleteAppDialog", () => {
  beforeEach(() => mocks.appRemoval.mockReset());
  afterEach(cleanup);

  it("lists what removing the app loses and the warning", async () => {
    mocks.appRemoval.mockResolvedValue({ ok: true, data: { lost: ["2 scopes", "3 deployments"], warnings: ["this app can't be registered again without installing the platform on the repository"] } });
    show();
    expect(await screen.findByText("2 scopes")).toBeInTheDocument();
    expect(screen.getByText("3 deployments")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("can't be registered again");
    expect(mocks.appRemoval).toHaveBeenCalledWith("p1", "a1");
  });

  it("still opens when the preview is refused", async () => {
    mocks.appRemoval.mockResolvedValue({ ok: false, error: "forbidden" });
    show();
    expect(await screen.findByRole("button", { name: "Delete app" })).toBeDisabled();
    expect(screen.queryByText(/loses/)).toBeNull();
  });
});
