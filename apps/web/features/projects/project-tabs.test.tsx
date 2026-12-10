import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ProjectTabs } from "./project-tabs";

afterEach(cleanup);

describe("ProjectTabs", () => {
  it("links the Context tab to the project's context page", () => {
    render(<ProjectTabs projectId="p1" active="context" />);

    const link = screen.getByRole("link", { name: "Context" });

    expect(link).toHaveAttribute("href", "/projects/p1/context");
    expect(link).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Apps" })).not.toHaveAttribute("aria-current");
  });
});
