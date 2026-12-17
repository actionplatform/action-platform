import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PageHeader } from "./page";
import { PageTabs } from "./page-tabs";

describe("responsive shared layout", () => {
  afterEach(cleanup);

  it("wraps the header actions and lets the title shrink", () => {
    render(<PageHeader title="Billing" actions={<button>One</button>} />);
    const actions = screen.getByRole("button", { name: "One" }).parentElement as HTMLElement;
    expect(actions.className).toContain("flex-wrap");
    expect(actions.className).toContain("min-w-0");
    expect(screen.getByRole("heading", { name: "Billing" }).className).toContain("min-w-0");
  });

  it("scrolls the tab row inside its own container", () => {
    render(<PageTabs label="Settings" tabs={[{ id: "a", label: "A" }]} active="a" />);
    expect(screen.getByRole("navigation", { name: "Settings" }).className).toContain("overflow-x-auto");
  });
});
