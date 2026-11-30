import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AppView } from "./model";
import { RepositoryPanel } from "./settings-tab";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));
vi.mock("./actions", () => ({ setAppHost: vi.fn() }));

function view(can: Record<string, boolean>): AppView {
  return { projectId: "p", appId: "a", repository: "org/repo", repositoryUrl: null, can } as unknown as AppView;
}

describe("RepositoryPanel", () => {
  afterEach(cleanup);

  it("offers the source host to a role that manages the project", () => {
    render(<RepositoryPanel view={view({ "project.manage": true, "app.flow": true })} hosts={[{ id: "h1", name: "GitHub", kind: "github" }]} />);
    expect(screen.getByText("Source host")).toBeInTheDocument();
  });

  it("hides it from a role with app.flow alone", () => {
    render(<RepositoryPanel view={view({ "project.manage": false, "app.flow": true })} hosts={[{ id: "h1", name: "GitHub", kind: "github" }]} />);
    expect(screen.queryByText("Source host")).not.toBeInTheDocument();
  });
});
