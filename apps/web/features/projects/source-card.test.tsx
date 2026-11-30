import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { AppView } from "./model";
import { SourceCard } from "./source-card";

function view(extra: Partial<AppView> = {}): AppView {
  return { sourceKind: "github", repository: "org/repo", ci: "github", services: ["db"], ...extra } as unknown as AppView;
}

describe("SourceCard", () => {
  afterEach(cleanup);

  it("shows source, repository and CI", () => {
    render(<SourceCard view={view()} base="/projects/p/apps/a" />);
    expect(screen.getByText("GitHub")).toBeInTheDocument();
    expect(screen.getByText("org/repo")).toBeInTheDocument();
    expect(screen.getByText("GitHub Actions")).toBeInTheDocument();
    expect(screen.queryByText("db")).not.toBeInTheDocument();
  });

  it("keeps the empty states", () => {
    render(<SourceCard view={view({ sourceKind: null, repository: null, ci: null })} base="/projects/p/apps/a" />);
    expect(screen.getAllByText("None")).toHaveLength(2);
    expect(screen.getByText("Not configured")).toBeInTheDocument();
  });
});
