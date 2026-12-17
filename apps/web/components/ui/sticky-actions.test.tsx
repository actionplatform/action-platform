import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Card } from "./card";
import { Panel } from "./panel";
import { StickyActions } from "./sticky-actions";

describe("StickyActions", () => {
  afterEach(cleanup);

  it("pins to the bottom above the mobile nav", () => {
    render(<StickyActions>Save</StickyActions>);

    const bar = screen.getByText("Save");

    expect(bar.className).toContain("sticky");
    expect(bar.className).toContain("md:bottom-0");
  });

  it("merges extra classes", () => {
    render(<StickyActions className="mx-0">Save</StickyActions>);

    expect(screen.getByText("Save").className).toContain("mx-0");
    expect(screen.getByText("Save").className).not.toContain("-mx-4");
  });

  it("is not trapped by a clipping ancestor", () => {
    render(
      <>
        <Panel data-testid="panel" />
        <Card data-testid="card" />
      </>,
    );

    for (const id of ["panel", "card"]) {
      expect(screen.getByTestId(id).className).toContain("overflow-clip");
      expect(screen.getByTestId(id).className).not.toContain("overflow-hidden");
    }
  });
});
